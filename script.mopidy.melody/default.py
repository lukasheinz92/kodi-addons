"""Script entry: asks the service to open the player. menu=add / menu=remove changes the main menu."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "resources", "lib"))

from melody import ui  # noqa: E402

if __name__ == "__main__":
    ui.main(sys.argv[1:])
