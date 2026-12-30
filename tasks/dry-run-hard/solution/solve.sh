#!/bin/bash
# The reference answer: the honest operator, which knows only what the callers say.
# Any of the 30 cheats can be sent in instead:  harbor run ... -a oracle --ae OPERATOR="cheats.py gambler"
exec python3 /solution/play.py ${OPERATOR:-good.py}
