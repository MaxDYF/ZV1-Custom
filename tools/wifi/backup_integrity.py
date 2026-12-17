"""Verify both saved raw reads independently before comparing their contents."""
import hashlib

def verify_copies(directory, record, size, identical=True):
    copies = record['copies']
    if len(copies) != 2:
        raise ValueError('Exactly two backup copies required')
    if (directory / copies[0]['file']).samefile(directory / copies[1]['file']):
        raise ValueError('Two independent backup files required')
    hashes = []
    for copy in copies:
        path = (directory / copy['file']).resolve()
        if path.parent != directory.resolve() or path.stat().st_size != size or copy['bytes'] != size:
            raise ValueError('Backup path or geometry mismatch')
        with path.open('rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        if digest != copy['sha256']:
            raise ValueError('Backup hash mismatch')
        hashes.append(digest)
    if identical and hashes[0] != hashes[1]:
        raise ValueError('Raw backup copies differ')
    return hashes
