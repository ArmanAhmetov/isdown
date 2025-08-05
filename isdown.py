import config
import time
import requests
import json
from set_session import new_session
import logging

file_json = config.FILE_JSON
url_get_services = config.GET_SERVICE_HOOK
proxy = config.PROXY
all_incidents_data_cache = []
headers = {'Authorization': f'Bearer {config.TOKEN_API_ISDOWN}'}


def open_json_file(file_name):
    with open(file_name, "r", encoding='utf-8') as file:
        data = json.load(file)
    return data

def download(url, headers):
    try:
        s = new_session(proxy, url)
        r = s.get(url, headers=headers)
        if r.status_code == 200:
            return r.json()
        else:
            logging.error(f"Ошибка при получения данных isdown: код ответа - {r.status_code}")
    except Exception as e:
        logging.error(f"Ошибка при получения данных isdown: {e}")
        return e


def send_to_telegram(text_notification):
    url = f'https://api.telegram.org/bot{config.BOT_TOKEN}/sendMessage'
    try:
        params = {'chat_id': {config.CHAT_ID}, 'text': text_notification}
        r = requests.post(url, data=params)
        if r.status_code == 200:
            return True
        else:
            logging.error(f"Не отправлено в телеграм: {text_notification} \n Код ответа: {r.status_code}")
    except Exception as e:
        logging.error(f"Не отправлено в телеграм: {text_notification} \n Ошибка: {e}")
    return False



def get_services():
    try:
        r = download(url_get_services, headers)
        if isinstance(r, dict):
            return list(serv['attributes']['urlname'] for serv in r['data'])
        else:
            return []
    except Exception as e:
        logging.error(f"Ошибка при получения данных isdown: {e}")

def create_notification(incident):

    if incident['incident_id'] != 0:
        vendor_description = incident["description"]
        vendor_description_rus = '(Вставить перевод)'
        status_vendor = incident['status']

        list_components = ', '.join(comp for comp in incident["components"])
        if incident["status"] == 'ok':
            vendor_description = 'Problem has been resolved. The service is working normally'
            vendor_description_rus = 'Проблема устранена. Сервис работает корректно.'
            status_vendor = incident['status_old']
            if incident['status_old'] == 'major' and incident["status_yandex"] == 'Major':
                symbol = "🚨✅"
            else:
                symbol = "✅"
        elif incident["status"] == 'major' and incident["status_yandex"] == 'Major':
            symbol = "🚨🚨🚨"
        elif incident["status"] == 'minor' and incident["status_yandex"] == 'Major':
            symbol = "⚠️❗️"
        else:
            symbol = "⚠️️"
        if incident['incident_update']:
            update_ru = '✏️ Обновление информации:\n'
            update_en = '✏️ Updates:\n'
        else:
            update_ru = update_en = ''

        text_notification = (f'{update_ru}{symbol} {incident["name"]} - (Вставить перевод)\n'
                             f'Влияние: {status_vendor.capitalize()} - {incident["status_yandex"]}\n'
                             f'Сообщение вендора: {vendor_description_rus}\n'
                             f'Затронутые компоненты: {list_components}\n\n'
                             f'{update_en}{symbol} {incident["name"]} - {incident["title"]}\n'
                             f'Level: {status_vendor.capitalize()} - {incident["status_yandex"]}\n'
                             f'Vendor description: {vendor_description}\n'
                             f'Components affected: {list_components}\n\n'
                             f'ID инцидента: {incident["incident_id"]}\n'
                             f'Время создания инцидента: {(incident["created_at"])}'  # + timedelta(hours=3)).strftime("%d-%m-%Y %H:%M:%S")}
                             )
    else:
        if incident["status"] == 'maintenance':
            text_notification = (f'{incident["name"]} is ongoing MAINTENANCE\n'
                                 f'Check for more details in the Official Status page {incident["status_page_url"]}')
        else:
            text_notification = (f'{incident["name"]} is OK\n'
                                 f' Status changed from MAINTENANCE to OK')
    return send_to_telegram(text_notification)


def is_change_incident(service_incident, incident_cache):
    if (service_incident['attributes']['title'] != incident_cache[
        'title'] or service_incident['attributes'][
            'description'] != incident_cache[
            'description'] or service_incident['attributes'][
            'status'] != incident_cache[
            'status'] or service_incident['attributes'][
            'components'].sort() != incident_cache[
            'components'].sort()) or service_incident['attributes'][
        'components'].__len__() != \
            incident_cache['components'].__len__():
        return True
    return False


def loop():

    while True:
        services_components = open_json_file(file_json)
        temp = []
        services = get_services()
        if not services:
            continue
        for item in services:
            url_service = f'{url_get_services}/{item}'
            service = download(url_service, headers)

            if isinstance(service, dict):
                if 'ongoing_incidents' in service['data']['attributes']:
                    for service_incident in service['data']['attributes']['ongoing_incidents']['data']:
                        status_yandex = None
                        for component in service_incident['attributes']['components']:
                            if component in services_components['Minor'] and status_yandex != 'Major':
                                status_yandex = 'Minor'
                            elif component in services_components['Major']:
                                status_yandex = 'Major'
                                break

                        for incident_cache in all_incidents_data_cache:
                            if incident_cache['service_id'] == service['data']['id'] and incident_cache[
                                'incident_id'] == service_incident['id']:
                                if is_change_incident(service_incident, incident_cache):
                                    incident_copy = incident_cache.copy()
                                    incident_copy['incident_update'] = True
                                    incident_copy['title'] = service_incident['attributes']['title']
                                    incident_copy['description'] = service_incident['attributes'][
                                        'description']
                                    incident_copy['status'] = service_incident['attributes'][
                                        'status']
                                    incident_copy['status_old'] = service_incident['attributes'][
                                        'status']
                                    incident_copy['status_yandex'] = status_yandex
                                    incident_copy['components'] = service_incident['attributes'][
                                        'components']
                                    if create_notification(incident_copy):
                                        temp.append(incident_copy)
                                        all_incidents_data_cache.pop(all_incidents_data_cache.index(incident_cache))
                                    else:
                                        temp.append(all_incidents_data_cache.pop(all_incidents_data_cache.index(incident_cache)))
                                else:
                                    temp.append(all_incidents_data_cache.pop(all_incidents_data_cache.index(incident_cache)))        
                                break
                        else:
                            if status_yandex is not None:
                                new_inc = {"incident_id": service_incident['id'], 'service_id': service['data']['id'],
                                           "incident_update": False,
                                           "name": service['data']['attributes']['name'],
                                     "status_yandex": status_yandex,
                                     "title": service_incident['attributes']['title'],
                                     "description": service_incident['attributes']['description'],
                                     "status": service_incident['attributes']['status'],
                                     "status_old": service_incident["attributes"]['status'],
                                     "components":
                                         service_incident['attributes']['components'],
                                     "created_at": service_incident['attributes']['created_at'],
                                    }
                                if create_notification(new_inc):
                                    temp.append(new_inc)

                if service['data']['attributes']['status'] == 'maintenance':
                    for incident_cache in all_incidents_data_cache.copy():
                        if incident_cache['service_id'] == service['data']['id'] and incident_cache['status'] == 'maintenance':
                            temp.append(all_incidents_data_cache.pop(all_incidents_data_cache.index(incident_cache)))
                            break
                    else:
                        new_maintenance = {'service_id': service['data']['id'],
                                           'incident_id': 0,
                                           "name": service['data']['attributes']['name'],
                                           "status": service['data']['attributes']['status'],
                                           "status_page_url": service['data']['attributes']['status_page_url']}
                        if create_notification(new_maintenance):
                            temp.append(new_maintenance)

                for incident_cache in all_incidents_data_cache.copy():
                    if incident_cache['service_id'] == service['data']['id']:
                        incident_cache['status'] = 'ok'
                        incident_cache['incident_update'] = False
                        if create_notification(incident_cache):
                            all_incidents_data_cache.pop(all_incidents_data_cache.index(incident_cache))

            time.sleep(2)
        all_incidents_data_cache.extend(temp)




if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO, filename=config.LOG_FILE, format="%(asctime)s %(levelname)s %(message)s")
    logging.info('Start')

    loop()
