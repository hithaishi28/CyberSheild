
const api = async (path, body) => {
  const baseUrl = (
    window.CYBERSHIELD_API_BASE || `${location.origin}/api`
  ).replace(/\/$/, '');

  const endpoint = path.startsWith('/api/')
    ? `${baseUrl}${path.slice(4)}`
    : `${baseUrl}${path}`;

  const response = await fetch(endpoint, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json'
    },
    credentials: 'include',
    body: JSON.stringify(body)
  });

  const data = await response.json();

  if (!response.ok) {
    throw new Error(data.error || 'Please try again.');
  }

  return data;
};

const root = document.documentElement;
const stored = localStorage.getItem('cybershield-theme') || 'dark';

root.dataset.theme = stored;

const toggle = document.querySelector('#themeToggle');

const draw = () => {
  toggle.textContent =
    root.dataset.theme === 'dark'
      ? 'â˜€ Light mode'
      : 'â— Dark mode';
};

draw();

toggle.onclick = () => {
  root.dataset.theme =
    root.dataset.theme === 'dark' ? 'light' : 'dark';

  localStorage.setItem('cybershield-theme', root.dataset.theme);
  draw();
};

const login = document.querySelector('#loginView');
const reg = document.querySelector('#registerView');
const notice = document.querySelector('#notice');

document.querySelector('#showRegister').onclick = () => {
  login.hidden = true;
  reg.hidden = false;
};

document.querySelector('#showLogin').onclick = () => {
  reg.hidden = true;
  login.hidden = false;
};

function bind(id, path) {
  document.querySelector(id).onsubmit = async e => {
    e.preventDefault();
    notice.textContent = '';

    const form = new FormData(e.currentTarget);
    const data = Object.fromEntries(form);

    if (data.age) {
      data.age = Number(data.age);
    }

    try {
      await api(path, data);
      location.assign('/dashboard.html');
    } catch (err) {
      notice.textContent = err.message;
    }
  };
}

bind('#loginForm', '/api/auth/login');
bind('#registerForm', '/api/auth/register');

