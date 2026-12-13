# =============================================================================
# beat/main.py: START BEAT HERE
# =============================================================================
# HOW TO RUN: open this file in Positron and press Run (top right).
# The BEAT window opens; close it to finish.
#
# (Later, the packaged app will run this same file when you double-click
# the BEAT icon, so nobody else needs Positron or Python.)
# =============================================================================

import os
import sys

# Lets Python find the "beat" folder however this file is started
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from beat.main_window import run

run()
