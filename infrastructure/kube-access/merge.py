#!/usr/bin/env python3
"""Merge K3s credentials into one controller kubeconfig without printing them."""
import copy
import os
import re
from pathlib import Path
import sys
import tempfile

import yaml


def merge_named(items, name, value):
    replacement = {'name': name, **value}
    result = [item for item in items if item.get('name') != name]
    result.append(replacement)
    return result


def exclusive_name(preferred, fallback, key, contexts, objects, target_exists, context_name):
    """Avoid changing a cluster or user referenced by another context."""
    referenced = {item.get('context', {}).get(key) for item in contexts
                  if item.get('name') != context_name}
    occupied = {item.get('name') for item in objects}
    if preferred not in referenced and (target_exists or preferred not in occupied):
        return preferred
    names = {item.get('name') for item in objects} | referenced
    candidate = fallback
    suffix = 2
    while candidate in names:
        candidate = f'{fallback}-{suffix}'
        suffix += 1
    return candidate


def main():
    source = yaml.safe_load(sys.stdin.read())
    address = sys.argv[1]
    target = Path(os.environ.get('KUBECONFIG', '').split(os.pathsep)[0] or '~/.kube/config').expanduser().resolve()
    existing = yaml.safe_load(target.read_text()) if target.exists() else None
    existing = existing or {'apiVersion': 'v1', 'kind': 'Config', 'clusters': [], 'users': [], 'contexts': []}
    config = copy.deepcopy(existing)
    context_name = sys.argv[2]
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,62}', context_name):
        raise SystemExit('Invalid context name')
    previous = next((item for item in config.get('contexts', []) if item.get('name') == context_name), None)
    old_context = previous.get('context', {}) if previous else {}
    cluster_name = exclusive_name(old_context.get('cluster', context_name), context_name + '-private', 'cluster', config.get('contexts', []), config.get('clusters', []), bool(previous), context_name)
    user_name = exclusive_name(old_context.get('user', context_name), context_name + '-private', 'user', config.get('contexts', []), config.get('users', []), bool(previous), context_name)
    source_context = source['contexts'][0]['context']
    source_cluster = next(item['cluster'] for item in source['clusters'] if item['name'] == source_context['cluster'])
    source_user = next(item['user'] for item in source['users'] if item['name'] == source_context['user'])
    cluster = copy.deepcopy(source_cluster)
    cluster['server'] = 'https://' + address + ':6443'
    context = copy.deepcopy(old_context)
    context.update({'cluster': cluster_name, 'user': user_name})
    config['clusters'] = merge_named(config.get('clusters', []), cluster_name, {'cluster': cluster})
    config['users'] = merge_named(config.get('users', []), user_name, {'user': source_user})
    config['contexts'] = merge_named(config.get('contexts', []), context_name, {'context': context})
    if not config.get('current-context'):
        config['current-context'] = context_name
    if config == existing:
        print('unchanged')
        return
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix='.kubeconfig-', dir=target.parent)
    try:
        with os.fdopen(descriptor, 'w') as stream:
            yaml.safe_dump(config, stream, default_flow_style=False, sort_keys=False)
        os.chmod(temporary, 0o600)
        os.replace(temporary, target)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    print('updated')


if __name__ == '__main__':
    main()
