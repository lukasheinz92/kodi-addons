"""Service entry: the only long-running part, see melody/home.py."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "resources", "lib"))

from melody import home  # noqa: E402

if __name__ == "__main__":
    home.run()
