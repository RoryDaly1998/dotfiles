from unittest.mock import Mock

##############################################
### HELPERS FOR test_wait_for_reviewers.py ###
##############################################


def build_marker(modified):
    marker = Mock()
    marker.stat.return_value.st_mtime = modified
    return marker
