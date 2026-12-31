"""Errors to report to the person running MethodTrace.

Library functions (load_profile, batch, make_map, ...) raise
MethodTraceError for a problem with the input: a file that is missing
or wrong, options that cannot go together. It is a ValueError, so code
that calls them can catch it and go on. Only the command-line entry
points (the main functions, decorated with reported) turn it into a
message and an exit status, as SystemExit does. They do the same with
a file that is not there.
"""
import functools


class MethodTraceError(ValueError):
    """A problem with the input, to report as a message (no traceback)."""


def reported(main):
    """Decorate a main function: a MethodTraceError ends the program with
    its message (exit status 1), as SystemExit(message) does. So does a
    file that is not there, such as a name with a slip."""
    @functools.wraps(main)
    def wrapper(*args, **kwargs):
        try:
            return main(*args, **kwargs)
        except MethodTraceError as e:
            raise SystemExit(str(e)) from None
        except FileNotFoundError as e:
            raise SystemExit(f"{e.filename}: no such file or folder." if e.filename else str(e)) from None
    return wrapper
