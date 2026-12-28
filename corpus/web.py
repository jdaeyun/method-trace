"""Get a URL, for the scripts in corpus/: an error that may pass is tried again.

Tried again: no connection, a connection lost while reading the answer, and
the HTTP errors 429, 500, 502, 503 and 504. Any other HTTP error (403, 404)
is raised at once. Between two tries it waits 1, 2, 4 ... seconds, or as
long as the server asks for (Retry-After, at most MAX_WAIT).
Standard library only.
"""
import http.client
import time
import urllib.error
import urllib.request

PASSING = (429, 500, 502, 503, 504)
MAX_WAIT = 60
# HTTPError is one of the OSErrors; IncompleteRead is an HTTPException
ERRORS = (OSError, http.client.HTTPException)


def read(url, timeout=60):
    """The bytes at the URL, tried once."""
    request = urllib.request.Request(url, headers={"User-Agent": "MethodTrace"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def wait(error, attempt):
    """Wait before the next try (attempt: 0 after the first)."""
    asked = str((getattr(error, "headers", None) or {}).get("Retry-After") or "")
    time.sleep(max(2 ** attempt, min(int(asked), MAX_WAIT)) if asked.isdigit() else 2 ** attempt)


def get(url, tries=4, timeout=60):
    """The bytes at the URL. Raises the last error (one of ERRORS)."""
    for attempt in range(tries):
        try:
            return read(url, timeout)
        except ERRORS as error:
            lasting = isinstance(error, urllib.error.HTTPError) and error.code not in PASSING
            if lasting or attempt == tries - 1:
                raise
            wait(error, attempt)


def reason(error):
    """An error in a few words, for a message."""
    return str(getattr(error, "reason", None) or error or type(error).__name__)
