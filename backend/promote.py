"""Offline administrative provisioning from the server console."""

from .db import users, write, audit
import sys

if __name__ == "__main__":
    name = sys.argv[1]
    if not write(
        users.update()
        .where(users.c.name == name)
        .values(role="Administrator", session=None)
    ).rowcount:
        raise SystemExit("Unknown username")
    audit("console", "Promoted " + name)
