"""Plugin entry: the days of one month for the calendar panel on the home screen."""
import sys

from resources.lib import home

if __name__ == "__main__":
    home.serve(int(sys.argv[1]), sys.argv[2])
