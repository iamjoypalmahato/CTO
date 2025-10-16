from __future__ import annotations

import logging
import threading
import time
from typing import Any, Dict, Iterable, Optional
from urllib import robotparser
from urllib.parse import urljoin, urlparse

import requests
from requests import Response
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


class RobotsDisallowedError(RuntimeError):
    """Raised when a request is blocked by robots.txt rules."""


class HTTPClient:
    """Wrapper around ``requests`` providing polite scraping behaviour."""

    DEFAULT_STATUS_FORCE_LIST: Iterable[int] = (429, 500, 502, 503, 504)

    def __init__(
        self,
        *,
        headers: Optional[Dict[str, str]] = None,
        user_agent: str = "scraper-pipeline/0.1",
        timeout: float = 10.0,
        max_retries: int = 3,
        backoff_factor: float = 0.5,
        rate_limit_per_second: Optional[float] = 1.0,
        polite_delay: float = 0.0,
        respect_robots: bool = True,
        status_forcelist: Optional[Iterable[int]] = None,
        logger: Optional[logging.Logger] = None,
    ) -> None:
        self.session = requests.Session()
        self.timeout = timeout
        self.rate_limit_per_second = rate_limit_per_second
        self.polite_delay = polite_delay
        self.respect_robots = respect_robots
        self.logger = logger or logging.getLogger(self.__class__.__name__)
        self._robot_parsers: Dict[str, robotparser.RobotFileParser] = {}
        self._last_request_time: Dict[str, float] = {}
        self._lock = threading.Lock()

        default_headers = {
            "User-Agent": user_agent,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        }
        if headers:
            default_headers.update(headers)
        self.session.headers.update(default_headers)

        retry_strategy = Retry(
            total=max_retries,
            read=max_retries,
            connect=max_retries,
            backoff_factor=backoff_factor,
            status_forcelist=tuple(status_forcelist or self.DEFAULT_STATUS_FORCE_LIST),
            respect_retry_after_header=True,
            allowed_methods=("HEAD", "GET", "OPTIONS", "POST"),
        )

        adapter = HTTPAdapter(max_retries=retry_strategy)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def request(
        self,
        method: str,
        url: str,
        *,
        params: Optional[Dict[str, Any]] = None,
        data: Any = None,
        json: Any = None,
        headers: Optional[Dict[str, str]] = None,
        timeout: Optional[float] = None,
        raise_for_status: bool = True,
        allow_robots_bypass: bool = False,
        **kwargs: Any,
    ) -> Response:
        """Perform an HTTP request respecting rate limits and robots.txt."""

        self.logger.debug("Preparing %s request to %s", method.upper(), url)
        if self.respect_robots and not allow_robots_bypass and not self._can_fetch(url):
            message = f"Request to {url} blocked by robots.txt"
            self.logger.warning(message)
            raise RobotsDisallowedError(message)

        self._apply_rate_limit(url)
        merged_headers = self._merge_headers(headers)

        try:
            response = self.session.request(
                method=method,
                url=url,
                params=params,
                data=data,
                json=json,
                headers=merged_headers,
                timeout=timeout or self.timeout,
                **kwargs,
            )
        except requests.RequestException as exc:
            self.logger.error("HTTP %s request to %s failed: %s", method.upper(), url, exc)
            raise

        if raise_for_status:
            try:
                response.raise_for_status()
            except requests.HTTPError:
                self.logger.error(
                    "Received error response %s for %s %s",
                    response.status_code,
                    method.upper(),
                    url,
                )
                raise

        return response

    def get(self, url: str, **kwargs: Any) -> Response:
        return self.request("GET", url, **kwargs)

    def post(self, url: str, **kwargs: Any) -> Response:
        return self.request("POST", url, **kwargs)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    def _merge_headers(self, headers: Optional[Dict[str, str]]) -> Dict[str, str]:
        if not headers:
            return dict(self.session.headers)
        merged = dict(self.session.headers)
        merged.update(headers)
        return merged

    def _apply_rate_limit(self, url: str) -> None:
        if not self.rate_limit_per_second and not self.polite_delay:
            return

        parsed = urlparse(url)
        host = parsed.netloc
        now = time.monotonic()

        with self._lock:
            last_time = self._last_request_time.get(host)
            min_interval = 0.0
            if self.rate_limit_per_second and self.rate_limit_per_second > 0:
                min_interval = max(min_interval, 1.0 / self.rate_limit_per_second)
            if self.polite_delay and self.polite_delay > 0:
                min_interval = max(min_interval, self.polite_delay)

            if last_time:
                elapsed = now - last_time
                wait_for = min_interval - elapsed
                if wait_for > 0:
                    self.logger.debug("Sleeping %.2fs to respect rate limits", wait_for)
                    time.sleep(wait_for)
            self._last_request_time[host] = time.monotonic()

    def _can_fetch(self, url: str) -> bool:
        parser = self._get_robot_parser(url)
        if parser is None:
            return True
        user_agent = self.session.headers.get("User-Agent", "*")
        try:
            return parser.can_fetch(user_agent, url)
        except Exception as exc:  # pragma: no cover - defensive
            self.logger.warning("Failed to evaluate robots.txt for %s: %s", url, exc)
            return True

    def _get_robot_parser(self, url: str) -> Optional[robotparser.RobotFileParser]:
        parsed = urlparse(url)
        if not parsed.scheme or not parsed.netloc:
            return None
        base = f"{parsed.scheme}://{parsed.netloc}"
        if base in self._robot_parsers:
            return self._robot_parsers[base]

        robots_url = urljoin(base, "/robots.txt")
        parser = robotparser.RobotFileParser()
        parser.set_url(robots_url)

        try:
            self.logger.debug("Fetching robots.txt from %s", robots_url)
            response = self.session.get(robots_url, timeout=self.timeout)
            if response.status_code >= 400:
                self.logger.info(
                    "Robots.txt not available at %s (status %s)",
                    robots_url,
                    response.status_code,
                )
                parser.parse([])
            else:
                parser.parse(response.text.splitlines())
        except requests.RequestException as exc:
            self.logger.info("Unable to download robots.txt from %s: %s", robots_url, exc)
            parser.parse([])

        self._robot_parsers[base] = parser
        return parser
