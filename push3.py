"""push3: tools for developing on a Push 3 standalone, from a computer on the same Wi-Fi.

    python push3.py pair                       pair with the Push once (it shows a code)
    python push3.py pair <code>
    python push3.py screenshot [file.png]      the Push screen as a picture
    python push3.py read "<push file>" [file]  a file from the Push, e.g. a device's log
    python push3.py replace "<push folder>" <files...>
                                               make a folder in the User Library hold exactly these files

Live on the Push itself (tracks, clips, loading devices) is live13cli's job: see live13cli/README.md,
"Push 3 standalone".
"""

import sys

from push3_tools import push_web

if __name__ == "__main__":
    sys.exit(push_web.main(sys.argv[1:]))
