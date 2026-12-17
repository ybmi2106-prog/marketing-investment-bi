"""
http.py

A small wrapper around `requests` that both extract scripts use. It adds two
things plain requests.get() doesn't give us:

    1. A timeout, so a stuck API can't freeze the pipeline forever.
    2. A few retries with a short pause, because public APIs sometimes
       fail once and then work fine on the next try.
"""

import time

import requests

from config import settings
from src.utils.logger import get_logger

log = get_logger(__name__)


def get_with_retry(url, params=None, stream=False, headers=None):
    """GET a URL, retrying a few times on network errors or 5xx answers."""

    last_error = None

    for attempt in range(1, settings.HTTP_RETRIES + 1):
        try:
            # Step 1: Make the request with our standard timeout.
            response = requests.get(
                url, params=params, stream=stream, headers=headers, timeout=settings.HTTP_TIMEOUT_SECONDS
            )

            # Step 2: A 5xx means the server had a problem on its side, which is
            #         worth retrying. A 4xx means our request is wrong, so retrying
            #         won't help and we fail straight away.
            if response.status_code >= 500:
                raise requests.HTTPError(f"Server error {response.status_code}")
            response.raise_for_status()
            return response

        except (requests.ConnectionError, requests.Timeout, requests.HTTPError) as error:
            is_client_error = (
                isinstance(error, requests.HTTPError)
                and error.response is not None
                and 400 <= error.response.status_code < 500
            )
            if is_client_error:
                raise

            # Step 3: Wait a bit longer after each failure (2s, 4s, 6s...) and try again.
            last_error = error
            log.info(f"Attempt {attempt} of {settings.HTTP_RETRIES} failed for {url}: {error}")
            if attempt < settings.HTTP_RETRIES:
                time.sleep(2 * attempt)

    # Step 4: Out of retries. Stop with a message that says what we were trying to reach.
    raise RuntimeError(f"Gave up on {url} after {settings.HTTP_RETRIES} attempts: {last_error}")
