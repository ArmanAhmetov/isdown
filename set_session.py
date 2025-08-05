import http
import json
import requests
import requests.adapters
import requests.auth
import tvmauth
import config


clientTVM = tvmauth.TvmClient(tvmauth.TvmApiClientSettings(self_tvm_id=2051785, self_secret=config.SELF_SECRET,
                                                           dsts={"animals-authorization-server": 2027812}))


class ProxyAuthToken(requests.adapters.HTTPAdapter):
    def __init__(self, token):
        super().__init__()
        self._token = token

    def proxy_headers(self, proxy):
        return {'Proxy-Authorization': f"Bearer {self._token}"}


def new_session(proxy, url):
    token = get_token(proxy, url)
    s = requests.Session()
    s.proxies['http'] = s.proxies['https'] = proxy
    proxy_auth = ProxyAuthToken(token)
    s.mount('http://', proxy_auth)
    s.mount('https://', proxy_auth)
    return s


def get_token(proxy, url):
    download_request = {
        'type': 'download',
        'target': url,
    }
    headers = {'X-Ya-Service-Ticket': clientTVM.get_service_ticket_for("animals-authorization-server")}
    data = [
        ('grant_type', 'client_credentials'),
        ('resource', proxy),
        ('authorization_details', json.dumps([download_request])),
    ]
    while True:
        r = requests.post(
            'https://proxy.yandex-team.ru/oauth2/token',
            data,
            headers=headers,
            verify='/app/IsDown_alerts/ca-certificates.crt',
            #verify='ca-certificates.crt',
            )
        
            
        if r.status_code == http.HTTPStatus.BAD_REQUEST:
            msg = r.json()
            if msg['error'] == 'authorization_pending':
                continue
        r.raise_for_status()

        return r.json()['access_token']
