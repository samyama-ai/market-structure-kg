"""Test doubles shared by the unit tests."""


class FakeEngine:
    """Stands in for etl.helpers.Engine: records each query, answers from a queue (a list, or an exception)."""

    def __init__(self, *answers):
        self.queries, self.answers = [], list(answers)

    def q(self, cypher, timeout=None):
        self.queries.append(cypher)
        a = self.answers.pop(0) if self.answers else []
        if isinstance(a, Exception):
            raise a
        return a
