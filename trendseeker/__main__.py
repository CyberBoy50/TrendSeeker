"""TrendSeeker entry point: ``python -m trendseeker ...``"""

import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
