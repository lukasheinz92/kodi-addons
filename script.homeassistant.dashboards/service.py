"""Service entry: refreshes the panel on the home screen while it is visible."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "resources", "lib"))

from hadash import home  # noqa: E402

if __name__ == "__main__":
    home.run()
