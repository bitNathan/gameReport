"""
When called send notification to ntfy using requests
"""

import requests


def ntfy(endpoint: str, s: str, tags: [str] = [""], priority="low"):
    print(s, flush=True)  # print / log locally regardless of ntfy failure
    try:
        r = requests.post(
            f"https://ntfy.sh/{endpoint}",
            data=s,
            headers={
                "Title": "grpt",
                "Priority": priority,
                "Tags": ','.join(tags),
            },
            timeout=10,
        )
        r.raise_for_status()
    except Exception as err:
        print(f"{err!r}")
