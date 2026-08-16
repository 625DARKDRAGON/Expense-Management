import pytest

PROTECTED_PAGES = ['/dashboard', '/transactions', '/debited', '/credited', '/monthly', '/limits']


def test_index_renders_landing_for_anonymous(client):
    resp = client.get('/')
    assert resp.status_code == 200


def test_auth_page_renders_for_anonymous(client):
    resp = client.get('/auth')
    assert resp.status_code == 200


@pytest.mark.parametrize('path', ['/', '/auth'])
def test_public_pages_redirect_logged_in_user_to_dashboard(client, logged_in, path):
    resp = client.get(path)
    assert resp.status_code == 302
    assert resp.headers['Location'].endswith('/dashboard')


@pytest.mark.parametrize('path', PROTECTED_PAGES)
def test_protected_pages_redirect_anonymous_to_index(client, path):
    resp = client.get(path)
    assert resp.status_code == 302
    assert resp.headers['Location'].endswith('/')


@pytest.mark.parametrize('path', PROTECTED_PAGES)
def test_protected_pages_render_for_logged_in_user(client, logged_in, path):
    resp = client.get(path)
    assert resp.status_code == 200
    assert logged_in['name'] in resp.get_data(as_text=True)
