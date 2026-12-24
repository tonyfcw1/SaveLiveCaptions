'''
This module contains the configuration for the function app.
'''
# Configuration for texthook

# The threshold for considering sentences as stable
# default is 3, meaning a sentence must be observed 3 times to be considered stable
STABLE_THRESHOLD = 3

# Start Windows Live Captions automatically when it is not already open.
LIVE_CAPTIONS_START_TIMEOUT = 15.0

# Windows always starts Live Captions with microphone audio disabled. The app
# will try to enable Settings > Preferences > Include microphone audio after it
# launches Live Captions. Set this to False to keep the Windows default.
AUTO_ENABLE_MICROPHONE = True

# Close Windows Live Captions when this application exits.
CLOSE_LIVE_CAPTIONS_ON_EXIT = True
