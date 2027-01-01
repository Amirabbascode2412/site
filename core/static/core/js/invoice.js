(function () {
  var btn = document.getElementById("print-invoice");
  if (btn) {
    btn.addEventListener("click", function () {
      window.print();
    });
  }
})();
