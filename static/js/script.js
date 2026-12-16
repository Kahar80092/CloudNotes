const themeButton = document.querySelector('.theme-button');
const root = document.documentElement;
const darkPreference = matchMedia('(prefers-color-scheme: dark)');

function showTheme() {
  const dark = root.dataset.theme ? root.dataset.theme === 'dark' : darkPreference.matches;
  themeButton.textContent = dark ? 'Light mode' : 'Dark mode';
  themeButton.setAttribute('aria-pressed', String(dark));
  return dark;
}

themeButton.addEventListener('click', () => {
  root.dataset.theme = showTheme() ? 'light' : 'dark';
  try { localStorage.setItem('cloudnotes-theme', root.dataset.theme); } catch {}
  showTheme();
});
darkPreference.addEventListener('change', showTheme);
showTheme();

const menu = document.querySelector('.menu-button');
const nav = document.querySelector('#site-nav');
menu.closest('.nav').classList.add('enhanced');
menu.addEventListener('click', () => {
  menu.setAttribute('aria-expanded', String(nav.classList.toggle('open')));
});

document.querySelectorAll('.dismiss').forEach(button => {
  button.addEventListener('click', () => button.closest('.toast').remove());
});

document.querySelectorAll('form[data-confirm]').forEach(form => {
  form.addEventListener('submit', event => {
    if (!confirm(form.dataset.confirm)) event.preventDefault();
  });
});

const upload = document.querySelector('#upload-form');
if (upload) {
  const input = document.querySelector('#pdf');
  const dropzone = document.querySelector('#dropzone');
  const label = document.querySelector('#file-label');
  const hint = label.textContent;
  const state = document.querySelector('#upload-state');
  const progress = state.querySelector('progress');
  const status = state.querySelector('span');
  const error = document.querySelector('#upload-error');
  const submit = upload.querySelector('button[type="submit"]');

  function showFile() {
    const file = input.files[0];
    label.textContent = file ? file.name : hint;
    let message = '';
    if (file && !file.name.toLowerCase().endsWith('.pdf')) message = 'Choose a PDF file.';
    if (file && file.size > Number(input.dataset.limit)) message = 'The PDF exceeds the upload limit.';
    input.setCustomValidity(message);
    error.textContent = message;
    error.hidden = !message;
  }

  input.addEventListener('change', showFile);
  dropzone.addEventListener('dragover', event => {
    event.preventDefault();
    dropzone.classList.add('dragging');
  });
  dropzone.addEventListener('dragleave', () => dropzone.classList.remove('dragging'));
  dropzone.addEventListener('drop', event => {
    event.preventDefault();
    dropzone.classList.remove('dragging');
    if (submit.disabled || !event.dataTransfer.files.length) return;
    const files = new DataTransfer();
    files.items.add(event.dataTransfer.files[0]);
    input.files = files.files;
    showFile();
  });

  upload.addEventListener('submit', event => {
    event.preventDefault();
    if (submit.disabled) return;
    const data = new FormData(upload);
    const xhr = new XMLHttpRequest();
    xhr.open('POST', upload.action);
    xhr.setRequestHeader('X-Requested-With', 'XMLHttpRequest');
    state.hidden = false;
    error.hidden = true;
    progress.removeAttribute('value');
    status.textContent = 'Uploading…';
    submit.disabled = true;

    function failed(message) {
      state.hidden = true;
      submit.disabled = false;
      error.textContent = message;
      error.hidden = false;
    }

    xhr.upload.addEventListener('progress', event => {
      if (!event.lengthComputable) return;
      progress.value = Math.round(event.loaded / event.total * 100);
      status.textContent = progress.value === 100 ? 'Saving note…' : `${progress.value}% uploaded`;
    });
    xhr.addEventListener('load', () => {
      if (xhr.status === 201) {
        location.assign(JSON.parse(xhr.responseText).location);
        return;
      }
      const page = new DOMParser().parseFromString(xhr.responseText, 'text/html');
      const message = page.querySelector('.toast span, .error-page p:not(.eyebrow)')?.textContent;
      failed(message || 'Upload failed. Please try again.');
    });
    xhr.addEventListener('error', () => failed('Connection lost. Check your connection and try again.'));
    xhr.send(data);
  });
}
