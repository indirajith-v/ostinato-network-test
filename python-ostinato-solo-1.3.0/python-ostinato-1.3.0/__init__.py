# Copyright (C) 2014-2017 Srivats P.
# 
# This file is part of "Ostinato Python API"
#
# This is proprietary software distributed under the specific license
# that came alongwith this software

import json
import logging
from os.path import dirname

with open(dirname(__file__) + '/pkg_info.json') as f:
    _info = json.load(f)

__version__ = _info['version']
__revision__ = _info['revision']

__log__ = logging.getLogger(__name__)
