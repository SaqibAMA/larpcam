class LarpError(Exception):
    pass


class BadPhoto(LarpError):
    """The message is shown to the user."""


class UnknownLarp(LarpError):
    pass


class OutOfLarps(LarpError):
    pass


class EveryoneOutOfLarps(LarpError):
    pass
