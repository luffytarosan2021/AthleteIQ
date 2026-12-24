const signupForm = document.getElementById("signup-form");

signupForm.addEventListener("submit", (event) => {
  event.preventDefault();
  const email = document.getElementById("email").value.trim();
  const name = document.getElementById("name").value.trim();
  const role = document.getElementById("role").value;

  localStorage.setItem("athleteiq_user", JSON.stringify({ name, email, role }));

  if (role === "athlete") {
    window.location.href = "./athlete-dashboard.html";
  } else {
    window.location.href = "./coach-dashboard.html";
  }
});
