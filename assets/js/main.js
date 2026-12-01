// hamburger mobile menu (template js/main.js equivalent)
(function () {
  var btn = document.querySelector('.js-toggle-mobile-menu');
  var menu = document.querySelector('.header-menu-title');
  if (btn && menu) {
    btn.addEventListener('click', function () { menu.classList.toggle('is-show'); });
  }
})();
