"""Script entry: opens the calendar window, optionally on a day (date=2026-12-24). month=-1 / month=1 moves the month of
the panel on the home screen."""
import re
import sys


def main(args):
    for arg in args:
        if re.match(r"^month=-?\d+$", arg):
            from resources.lib import home
            home.move(int(arg[6:]))
            return
    from resources.lib import ui
    ui.main(next((arg[5:] for arg in args if arg.startswith("date=")), ""))


if __name__ == "__main__":
    if sys.argv[0].startswith("plugin://"):
        # After an update from a version without plugin.py Kodi runs this file for the home panel until its restart.
        # It must never open the window: the panel would open it again and again, even over a playing video.
        from resources.lib import home
        home.serve(int(sys.argv[1]), sys.argv[2])
    else:
        main(sys.argv[1:])
