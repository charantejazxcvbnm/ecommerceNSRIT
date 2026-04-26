document.addEventListener("DOMContentLoaded", () => {
  const flash = document.querySelectorAll(".flash");
  flash.forEach((el) => {
    setTimeout(() => {
      el.style.transition = "opacity .45s ease, transform .45s ease";
      el.style.opacity = "0";
      el.style.transform = "translateY(-8px)";
    }, 2800);
  });
});
