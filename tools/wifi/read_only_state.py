"""Exact state gates for backups; never authorizes Wi-Fi writes."""
FACTORY = {'0x1070316': '54', '0x1071c54': '00', '0xa5000b': '09', '0xa5000c': '09'}
INSTALLED = {'0x1070316': '54', '0x1071c54': '01', '0xa5000b': '02', '0xa5000c': '16'}
FACTORY_SHA = '5b0152c3c936a26b2638023916bc739e2ec54804240296fe8f16af36d22cd11a'
INSTALLED_SHA = '34ff075845b6b897ed6b0af7e310d209ea7d4eb8ac9afbcedcddabd45823367f'

def verify_state(properties, library_sha, installed=False):
    if properties != (INSTALLED if installed else FACTORY):
        raise ValueError('Unexpected properties for selected read-only backup profile')
    if library_sha != (INSTALLED_SHA if installed else FACTORY_SHA):
        raise ValueError('Wi-Fi library does not match selected read-only backup profile')

