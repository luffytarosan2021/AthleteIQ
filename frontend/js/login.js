const loginForm = document.getElementById("login-form");
const emailInput = document.getElementById("email");
const passwordInput = document.getElementById("password");
const roleSelect = document.getElementById("role");
const demoAthleteBtn = document.getElementById("demo-athlete-btn");
const demoCoachBtn = document.getElementById("demo-coach-btn");

const DEMO_PROFILES = {
  athlete: {
    name: "Alex Runner",
    email: "athlete.demo@athleteiq.ai",
    password: "demo12345",
    role: "athlete"
  },
  coach: {
    name: "Coach Morgan",
    email: "coach.demo@athleteiq.ai",
    password: "demo12345",
    role: "coach"
  }
};

function goToDashboard(role) {
  if (role === "athlete") {
    window.location.href = "./athlete-dashboard.html";
  } else {
    window.location.href = "./coach-dashboard.html";
  }
}

function applyDemoProfile(profileKey, autoLogin = false) {
  const profile = DEMO_PROFILES[profileKey];
  if (!profile) return;
  emailInput.value = profile.email;
  passwordInput.value = profile.password;
  roleSelect.value = profile.role;
  if (autoLogin) {
    localStorage.setItem("athleteiq_user", JSON.stringify(profile));
    goToDashboard(profile.role);
  }
}

loginForm.addEventListener("submit", (event) => {
  event.preventDefault();
  const email = emailInput.value.trim();
  const role = roleSelect.value;
  const profile =
    DEMO_PROFILES.athlete.email === email
      ? DEMO_PROFILES.athlete
      : DEMO_PROFILES.coach.email === email
        ? DEMO_PROFILES.coach
        : { name: email.split("@")[0], email, role };

  localStorage.setItem("athleteiq_user", JSON.stringify(profile));
  goToDashboard(role);
});

demoAthleteBtn.addEventListener("click", () => applyDemoProfile("athlete", true));
demoCoachBtn.addEventListener("click", () => applyDemoProfile("coach", true));
