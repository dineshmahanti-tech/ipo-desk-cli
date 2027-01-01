(function () {
  try {
    var saved = localStorage.getItem('iloveipo_theme');
    var isDark = saved !== 'light';
    document.documentElement.classList.toggle('dark', isDark);
    document.documentElement.dataset.theme = isDark ? 'dark' : 'light';
  } catch (e) {
    document.documentElement.classList.add('dark');
    document.documentElement.dataset.theme = 'dark';
  }
})();
