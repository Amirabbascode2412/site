(function () {
  var box = document.getElementById('otp-timer');
  var resend = document.getElementById('otp-resend');
  var end = Date.now() + Number(box.dataset.seconds) * 1000;
  function tick() {
    var left = Math.max(0, Math.round((end - Date.now()) / 1000));
    resend.disabled = left > 0;
    box.textContent = left ? 'اعتبار کد: ' + Math.floor(left / 60) + ':' + String(left % 60).padStart(2, '0')
      : 'کد منقضی شد. «ارسال دوباره کد» را بزنید.';
    if (left) { setTimeout(tick, 1000); }
  }
  tick();
})();
