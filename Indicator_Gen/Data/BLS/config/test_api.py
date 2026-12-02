

import requests
from pathlib import Path



# r = requests.get(
#     "https://api.bls.gov/publicAPI/v2/timeseries/data/LNS14000000"
# )

# print(r.status_code)
# print(r.text[:500])


# FILE_API = Path(__file__).parent / 'api_key.txt'

# data = '{"seriesid": ["SMU13120600500000001", "SMU13120609000000001", "SMU39181400500000001", "SMU39181409000000001", "SMU29281400500000001", "SMU29281409000000001", "SMU21311400500000001", "SMU21311409000000001", "SMU47349800500000001", "SMU47349809000000001", "SMU31365400500000001", "SMU31365409000000001", "SMU04380600500000001", "SMU04380609000000001", "SMU42383000500000001", "SMU42383009000000001", "SMU06409000500000001", "SMU06409009000000001", "SMU06497000500000001", "SMU06497009000000001"], "startyear": 2000, "endyear": 2019, "registrationkey": "9f509b82fe604226862781b195172d2f"}'

# with open(FILE_API, 'r') as file:
#     api_key = file.read()

# url = 'https://api.bls.gov/publicAPI/v2/timeseries/data/'
# url_key = '?registrationkey={}'.format(api_key)
# headers = {'Content-type': 'application/json'}


# response = requests.post(
#     f"{url}{url_key}",
#     headers=headers,
#     data=data
# )

# print(response.status_code)
# print(f"{url}{url_key}")
# # print(response.text)


import requests

payload = {
    "seriesid": ["LNS14000000"]
}

r = requests.post(
    "https://api.bls.gov/publicAPI/v2/timeseries/data/",
    json=payload
)

# print(r.status_code)
# print(r.text)

print(r.headers)
print(r.text[:1000])