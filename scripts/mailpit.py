import json
import re
import time
from urllib.request import urlopen


def code(email):
    for _ in range(20):
        with urlopen("http://127.0.0.1:8025/api/v1/messages") as response:
            for message in json.load(response)["messages"]:
                if message["To"][0]["Address"] == email:
                    return re.search(r"\b\d{6}\b", message["Snippet"])[0]
        time.sleep(0.25)
    raise RuntimeError("No email received")
