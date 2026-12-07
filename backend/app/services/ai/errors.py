"""Failures a model provider can report.

Three kinds, because the agent responds to each differently:

* `ModelNotAvailable` - this name is unknown here. Another model may work.
* `ProviderBusy`      - the model is rate limited or out of capacity *now*.
                        Whether another model helps depends on the provider:
                        on a gateway each model is a different upstream, so it
                        usually does; on a single vendor's account the quota is
                        shared, so it does not.
* `AiUnavailable`     - everything else. Trying again will not help.
"""

from __future__ import annotations


class AiUnavailable(Exception):
    """The provider could not be reached or refused the request.

    Always carries a reason fit to show a user: the analysis continues without
    AI commentary rather than failing.
    """

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class ModelNotAvailable(AiUnavailable):
    """The named model does not exist for this key."""


class ProviderBusy(AiUnavailable):
    """The model is temporarily rate limited or saturated."""
