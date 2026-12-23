"""Upload to Flickr (their v1 API, shut down in 2023)."""
import requests


def upload(path):
    return requests.post("https://up.flickr.example/v1", files={"photo": open(path, "rb")})
