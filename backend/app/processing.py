from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from html.parser import HTMLParser
from time import perf_counter
from typing import Iterable
from urllib.error import HTTPError, URLError
from urllib.parse import quote_plus, urljoin, urlparse
from urllib.request import Request, urlopen
from uuid import UUID, uuid4
from xml.etree import ElementTree

from app.db import SessionLocal
from app.models import CrawlRequest, CrawlResult, SearchRequest, SitemapRequest


CRAWL_STATUS_NEW = "new"
CRAWL_STATUS_RUNNING = "running"
CRAWL_STATUS_FINISHED = "finished"
CRAWL_STATUS_CANCELING = "canceling"
CRAWL_STATUS_CANCELED = "canceled"
CRAWL_STATUS_FAILED = "failed"

DEFAULT_HEADERS = {
    "User-Agent": "SpraplyBot/0.1 (+https://github.com/Abhishek-yadv/Spraply)",
    "Accept": "text/html,application/xhtml+xml,application/xml,application/json;q=0.9,*/*;q=0.8",
}


class LinkExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[str] = []
        self.title: str = ""
        self._in_title = False
        self._text_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "a":
            attr_map = dict(attrs)
            href = attr_map.get("href")
            if href:
                self.links.append(href)
        elif tag == "title":
            self._in_title = True

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._in_title = False

    def handle_data(self, data: str) -> None:
        stripped = data.strip()
        if not stripped:
            return
        if self._in_title:
            self.title += stripped
        self._text_parts.append(stripped)

    @property
    def text(self) -> str:
        return " ".join(self._text_parts)


def schedule_crawl_request(crawl_request_id: UUID) -> None:
    _process_crawl_request(crawl_request_id)


def schedule_search_request(search_request_id: UUID) -> None:
    _process_search_request(search_request_id)


def schedule_sitemap_request(sitemap_request_id: UUID) -> None:
    _process_sitemap_request(sitemap_request_id)


def _fetch_bytes(url: str, headers: dict[str, str] | None = None) -> tuple[bytes, str]:
    request = Request(url, headers=headers or DEFAULT_HEADERS)
    with urlopen(request, timeout=20) as response:
        content_type = response.headers.get_content_type()
        return response.read(), content_type


def _fetch_text(url: str, headers: dict[str, str] | None = None) -> str:
    body, _ = _fetch_bytes(url, headers=headers)
    return body.decode("utf-8", errors="replace")


def _normalize_links(base_url: str, links: Iterable[str], limit: int | None = None) -> list[str]:
    normalized: list[str] = []
    seen: set[str] = set()
    base_host = urlparse(base_url).netloc

    for link in links:
        absolute = urljoin(base_url, link)
        parsed = urlparse(absolute)
        if parsed.scheme not in {"http", "https"}:
            continue
        if parsed.netloc and parsed.netloc != base_host:
            continue
        cleaned = absolute.split("#", 1)[0]
        if cleaned in seen:
            continue
        seen.add(cleaned)
        normalized.append(cleaned)
        if limit is not None and len(normalized) >= limit:
            break

    return normalized


def _extract_page_data(url: str) -> dict:
    html = _fetch_text(url)
    parser = LinkExtractor()
    parser.feed(html)
    links = _normalize_links(url, parser.links, limit=200)
    excerpt = re.sub(r"\s+", " ", parser.text).strip()[:4000]
    return {
        "url": url,
        "title": parser.title or urlparse(url).netloc,
        "content": excerpt,
        "links": links,
    }


def _extract_sitemap_urls(url: str, ignore_sitemap_xml: bool) -> tuple[list[str], str]:
    if not ignore_sitemap_xml:
        sitemap_url = urljoin(url, "/sitemap.xml")
        try:
            xml_bytes, content_type = _fetch_bytes(sitemap_url)
            if content_type in {"application/xml", "text/xml"} or b"<urlset" in xml_bytes or b"<sitemapindex" in xml_bytes:
                root = ElementTree.fromstring(xml_bytes)
                namespace = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
                urls = []
                for element in root.iterfind(f".//{namespace}loc"):
                    if element.text:
                        urls.append(element.text.strip())
                unique_urls = _normalize_links(url, urls, limit=500)
                if unique_urls:
                    return unique_urls, "sitemap.xml"
        except (ElementTree.ParseError, HTTPError, URLError, TimeoutError, ValueError):
            pass

    page_data = _extract_page_data(url)
    return page_data["links"], "page-links"


def _set_failed(request_obj, error_message: str) -> None:
    request_obj.status = CRAWL_STATUS_FAILED
    if hasattr(request_obj, "result_json"):
        request_obj.result_json = {"error": error_message}
    elif hasattr(request_obj, "sitemap_path"):
        request_obj.sitemap_path = None


def _was_canceled(request_obj) -> bool:
    return request_obj.status == CRAWL_STATUS_CANCELING


def _process_crawl_request(crawl_request_id: UUID) -> None:
    db = SessionLocal()
    started = perf_counter()
    try:
        request_obj = db.get(CrawlRequest, crawl_request_id)
        if not request_obj or request_obj.status != CRAWL_STATUS_NEW:
            return

        request_obj.status = CRAWL_STATUS_RUNNING
        db.add(request_obj)
        db.commit()
        db.refresh(request_obj)

        collected_links: list[str] = []
        for url in request_obj.urls:
            db.refresh(request_obj)
            if _was_canceled(request_obj):
                request_obj.status = CRAWL_STATUS_CANCELED
                request_obj.duration_seconds = int(perf_counter() - started)
                db.add(request_obj)
                db.commit()
                return

            page_data = _extract_page_data(url)
            collected_links.extend(page_data["links"])
            db.add(
                CrawlResult(
                    uuid=uuid4(),
                    request_id=request_obj.uuid,
                    url=url,
                    result_json=page_data,
                )
            )

        request_obj.sitemap_path = "generated"
        request_obj.duration_seconds = int(perf_counter() - started)
        request_obj.status = CRAWL_STATUS_FINISHED
        db.add(request_obj)
        db.commit()
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        request_obj = db.get(CrawlRequest, crawl_request_id)
        if request_obj:
            request_obj.duration_seconds = int(perf_counter() - started)
            _set_failed(request_obj, str(exc))
            db.add(request_obj)
            db.commit()
    finally:
        db.close()


def _process_search_request(search_request_id: UUID) -> None:
    db = SessionLocal()
    started = perf_counter()
    try:
        request_obj = db.get(SearchRequest, search_request_id)
        if not request_obj or request_obj.status != CRAWL_STATUS_NEW:
            return

        request_obj.status = CRAWL_STATUS_RUNNING
        db.add(request_obj)
        db.commit()

        query = quote_plus(request_obj.query)
        payload = _fetch_text(f"https://api.duckduckgo.com/?q={query}&format=json&no_html=1&skip_disambig=1")
        response_json = json.loads(payload)

        results: list[dict] = []
        if response_json.get("AbstractURL"):
            results.append(
                {
                    "id": response_json["AbstractURL"],
                    "title": response_json.get("Heading") or request_obj.query,
                    "url": response_json["AbstractURL"],
                    "snippet": response_json.get("AbstractText") or "",
                    "description": response_json.get("AbstractText") or "",
                    "depth": request_obj.search_options.get("depth", "basic"),
                }
            )

        def append_topic(topic: dict) -> None:
            first_url = topic.get("FirstURL")
            text = topic.get("Text")
            if first_url and text:
                results.append(
                    {
                        "id": first_url,
                        "title": text.split(" - ", 1)[0],
                        "url": first_url,
                        "snippet": text,
                        "description": text,
                        "depth": request_obj.search_options.get("depth", "basic"),
                    }
                )

        for topic in response_json.get("RelatedTopics", []):
            if isinstance(topic, dict) and "Topics" in topic:
                for nested in topic["Topics"]:
                    append_topic(nested)
            elif isinstance(topic, dict):
                append_topic(topic)
            if len(results) >= request_obj.result_limit:
                break

        request_obj.result_json = results[: request_obj.result_limit]
        request_obj.duration_seconds = int(perf_counter() - started)
        request_obj.status = CRAWL_STATUS_FINISHED
        db.add(request_obj)
        db.commit()
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        request_obj = db.get(SearchRequest, search_request_id)
        if request_obj:
            request_obj.duration_seconds = int(perf_counter() - started)
            _set_failed(request_obj, str(exc))
            db.add(request_obj)
            db.commit()
    finally:
        db.close()


def _process_sitemap_request(sitemap_request_id: UUID) -> None:
    db = SessionLocal()
    started = perf_counter()
    try:
        request_obj = db.get(SitemapRequest, sitemap_request_id)
        if not request_obj or request_obj.status != CRAWL_STATUS_NEW:
            return

        request_obj.status = CRAWL_STATUS_RUNNING
        db.add(request_obj)
        db.commit()

        urls, source = _extract_sitemap_urls(
            request_obj.url,
            bool(request_obj.options.get("ignore_sitemap_xml", False)),
        )
        request_obj.result_json = {
            "source": source,
            "url": request_obj.url,
            "urls": urls,
        }
        request_obj.duration_seconds = int(perf_counter() - started)
        request_obj.status = CRAWL_STATUS_FINISHED
        db.add(request_obj)
        db.commit()
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        request_obj = db.get(SitemapRequest, sitemap_request_id)
        if request_obj:
            request_obj.duration_seconds = int(perf_counter() - started)
            _set_failed(request_obj, str(exc))
            db.add(request_obj)
            db.commit()
    finally:
        db.close()