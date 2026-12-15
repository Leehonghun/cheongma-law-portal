"""Serialize the custom Pages artifact after the repository's built-in Pages run.

The existing collector writes a legacy HTML snapshot to main. While Pages source
also builds main, deploying both simultaneously lets that legacy build win a race.
No repository settings, credentials, collector data, or access grants are changed.
"""
import json
import os
import time
from urllib.request import Request, urlopen


def active_builtin(runs, head):
    return [r for r in runs if r.get('head_sha') == head
            and r.get('path') == 'dynamic/pages/pages-build-deployment'
            and r.get('status') != 'completed']


def main():
    head = os.environ['PORTAL_HEAD']
    url = (os.environ['GITHUB_API_URL'] + '/repos/' + os.environ['GITHUB_REPOSITORY']
           + '/actions/runs?head_sha=' + head + '&per_page=100')
    for attempt in range(90):
        req = Request(url, headers={'Authorization': 'Bearer ' + os.environ['GH_TOKEN'],
                                    'Accept': 'application/vnd.github+json'})
        with urlopen(req, timeout=25) as response:
            runs = json.load(response)['workflow_runs']
        builtin = [r for r in runs if r.get('head_sha') == head
                   and r.get('path') == 'dynamic/pages/pages-build-deployment']
        if builtin and not active_builtin(runs, head):
            print('Built-in Pages deployment finished; publish the renewed shell last.')
            return
        if not builtin and attempt >= 11:
            print('No competing built-in Pages run registered; continue.')
            return
        print('Waiting for built-in Pages deployment:', attempt + 1, flush=True)
        time.sleep(5)
    raise RuntimeError('Competing Pages deployment still active; custom publication deferred')


if __name__ == '__main__':
    main()
