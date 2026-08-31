import json
import urllib.request
import urllib.error

base = 'http://localhost:8000'

signup_data = json.dumps({'name': 'Maya Stone', 'email': 'maya@example.com', 'password': 'secret123'}).encode()
signup_req = urllib.request.Request(base + '/api/signup', data=signup_data, headers={'Content-Type': 'application/json'}, method='POST')
try:
    signup_response = urllib.request.urlopen(signup_req)
    print('SIGNUP', signup_response.read().decode())
except urllib.error.HTTPError as exc:
    print('SIGNUP_ERR', exc.code, exc.read().decode())

task_data = json.dumps({
    'user_name': 'Maya Stone',
    'user_email': 'maya@example.com',
    'title': 'Landing page refresh',
    'category': 'design',
    'budget': '$700',
    'description': 'Need a conversion-focused landing page refresh with mobile polish and modern branding.'
}).encode()
task_req = urllib.request.Request(base + '/api/tasks', data=task_data, headers={'Content-Type': 'application/json'}, method='POST')
try:
    task_response = urllib.request.urlopen(task_req)
    print('TASK', task_response.read().decode())
except urllib.error.HTTPError as exc:
    print('TASK_ERR', exc.code, exc.read().decode())

print('TASKS_LIST', urllib.request.urlopen(base + '/api/tasks').read().decode())
