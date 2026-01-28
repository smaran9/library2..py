from main import app

with app.test_client() as client:
    resp = client.post('/signup', data={'username':'tester','password':'secret'})
    print('Status:', resp.status_code)
    print(resp.get_data(as_text=True))
