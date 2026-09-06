"""Offline self-improvement loop for DeployDesk.

This top-level package holds every module, test, and data file for the loop that
grades the live agent's answers and proposes fixes a human approves before they
ship. It reuses the ``deploydesk`` package (retrieval, eval, judge, schema) but
``deploydesk`` never imports this package: running the agent, its quality gate, or
its container touches no loop code. See ``docs/adr/0028-detach-self-improvement-loop.md``.
"""
