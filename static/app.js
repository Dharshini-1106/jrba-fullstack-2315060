// AI-assisted plain JavaScript controller for the separate authentication, dashboard, and booking views.
(() => {
  "use strict";

  const elements = {
    authView: document.getElementById("auth-view"),
    dashboardView: document.getElementById("dashboard-view"),
    bookingView: document.getElementById("booking-view"),
    dashboardNav: document.getElementById("dashboard-nav"),
    userInfo: document.getElementById("user-info"),
    logoutButton: document.getElementById("logout-btn"),
    heroTitle: document.getElementById("page-title"),
    dashboardSubtitle: document.getElementById("dashboard-subtitle"),
    message: document.getElementById("message"),
    loginForm: document.getElementById("login-form"),
    loginEmail: document.getElementById("login-email"),
    loginPassword: document.getElementById("login-password"),
    registerForm: document.getElementById("register-form"),
    registerName: document.getElementById("reg-name"),
    registerEmail: document.getElementById("reg-email"),
    registerPassword: document.getElementById("reg-password"),
    courtPreviewList: document.getElementById("court-preview-list"),
    bookingCount: document.getElementById("booking-count"),
    bookings: document.getElementById("my-bookings"),
    backButton: document.getElementById("back-to-dashboard"),
    bookingTitle: document.getElementById("booking-title"),
    courtSelect: document.getElementById("court-select"),
    dateInput: document.getElementById("date-input"),
    hoursSelect: document.getElementById("hours-select"),
    slots: document.getElementById("slots"),
    quote: document.getElementById("quote"),
    bookButton: document.getElementById("book-btn"),
  };

  let courts = [];
  let currentUser = null;
  let selectedHour = null;
  let quoteRequestNumber = 0;

  class ApiError extends Error {
    constructor(message, status) {
      super(message);
      this.status = status;
    }
  }

  async function requestJSON(url, options = {}) {
    let response;
    try {
      response = await fetch(url, options);
    } catch (_error) {
      throw new ApiError("Cannot reach the server. Check your connection and try again.", 0);
    }

    let payload = null;
    try {
      payload = await response.json();
    } catch (_error) {
      // A proxy or server error may return HTML instead of the API's JSON response.
    }

    if (!response.ok) {
      let message = payload && typeof payload.error === "string" ? payload.error : "";
      if (payload && payload.details && typeof payload.details === "object") {
        const detailText = Object.entries(payload.details)
          .map(([field, detail]) => `${field ? `${field}: ` : ""}${String(detail)}`)
          .join("; ");
        if (detailText) message = message ? `${message}: ${detailText}` : detailText;
      }
      throw new ApiError(message || `The request failed (${response.status}).`, response.status);
    }
    if (payload === null || typeof payload !== "object") {
      throw new ApiError("The server returned an unreadable response. Please try again.", response.status);
    }
    return payload;
  }

  function showMessage(text, kind = "success") {
    elements.message.textContent = text || "";
    elements.message.classList.toggle("error", kind === "error");
  }

  function setActiveNav(view) {
    elements.dashboardNav.querySelectorAll("[data-nav-view]").forEach((button) => {
      button.classList.toggle("active", button.dataset.navView === view);
    });
  }

  function showAuthView() {
    elements.authView.hidden = false;
    elements.dashboardView.hidden = true;
    elements.bookingView.hidden = true;
    elements.dashboardNav.hidden = true;
    elements.userInfo.hidden = true;
    elements.logoutButton.hidden = true;
  }

  function showDashboardView(nav = "dashboard") {
    if (!currentUser) {
      showAuthView();
      return;
    }
    elements.authView.hidden = true;
    elements.dashboardView.hidden = false;
    elements.bookingView.hidden = true;
    setActiveNav(nav);
  }

  function setAnonymousView() {
    currentUser = null;
    selectedHour = null;
    showAuthView();
    elements.userInfo.textContent = "";
    elements.bookButton.disabled = true;
    elements.slots.replaceChildren();
    elements.bookingCount.textContent = "0";
  }

  function setSignedInView(user) {
    currentUser = user;
    elements.userInfo.textContent = `Logged in as ${user.name}`;
    elements.userInfo.hidden = false;
    elements.logoutButton.hidden = false;
    elements.dashboardNav.hidden = false;
    elements.heroTitle.textContent = `Welcome back, ${user.name}!`;
    elements.dashboardSubtitle.textContent = "Book your next game with ease.";
    showDashboardView();
    renderCourtCards();
  }

  function courtById(id) {
    return courts.find((court) => String(court.id) === String(id)) || null;
  }

  // AI-assisted court cards use DOM text APIs for all database-provided values.
  function renderCourtCards() {
    const fragment = document.createDocumentFragment();
    const sportIcons = { Football: "⚽", Badminton: "🏸", Cricket: "🏏" };
    const sportClasses = { Football: "football", Badminton: "badminton", Cricket: "cricket" };

    courts.forEach((court) => {
      const card = document.createElement("li");
      card.className = "court-card";

      const artwork = document.createElement("div");
      artwork.className = `court-art court-art-${sportClasses[court.sport] || "generic"}`;
      const icon = document.createElement("span");
      icon.className = "court-art-icon";
      icon.setAttribute("aria-hidden", "true");
      icon.textContent = sportIcons[court.sport] || "🏟";
      const category = document.createElement("span");
      category.className = "court-art-tag";
      category.textContent = court.sport;
      artwork.append(icon, category);

      const details = document.createElement("div");
      details.className = "court-card-details";
      const name = document.createElement("h3");
      name.textContent = court.name;
      const sport = document.createElement("p");
      sport.textContent = court.sport;
      details.append(name, sport);

      const rate = document.createElement("p");
      rate.className = "court-card-rate";
      rate.textContent = `${formatRupees(court.price_per_hour)} / hour`;

      const bookNow = document.createElement("button");
      bookNow.type = "button";
      bookNow.className = "button button-accent court-book-button";
      bookNow.textContent = "Book Now";
      bookNow.addEventListener("click", () => openBooking(court.id));

      card.append(artwork, details, rate, bookNow);
      fragment.append(card);
    });

    if (courts.length === 0) {
      const empty = document.createElement("li");
      empty.className = "empty-state";
      empty.textContent = "No active courts are available right now.";
      fragment.append(empty);
    }
    elements.courtPreviewList.replaceChildren(fragment);
  }

  async function loadCourts() {
    try {
      const data = await requestJSON("/api/courts");
      courts = Array.isArray(data.courts) ? data.courts : [];
      const fragment = document.createDocumentFragment();
      courts.forEach((court) => {
        const option = document.createElement("option");
        option.value = String(court.id);
        option.textContent = `${court.name} · ${court.sport}`;
        fragment.append(option);
      });
      elements.courtSelect.replaceChildren(fragment);
      if (courts.length === 0) {
        const option = document.createElement("option");
        option.value = "";
        option.textContent = "No active courts available";
        elements.courtSelect.append(option);
      }
      renderCourtCards();
    } catch (error) {
      courts = [];
      const option = document.createElement("option");
      option.value = "";
      option.textContent = "Courts could not be loaded";
      elements.courtSelect.replaceChildren(option);
      renderCourtCards();
      showMessage(error.message, "error");
    }
  }

  function updateBookButton() {
    elements.bookButton.disabled = !currentUser || selectedHour === null || !courtById(elements.courtSelect.value);
  }

  function showSlotLoading() {
    const note = document.createElement("p");
    note.className = "loading-note";
    note.textContent = "Loading time slots…";
    elements.slots.replaceChildren(note);
  }

  async function updateQuote() {
    const requestNumber = ++quoteRequestNumber;
    const court = courtById(elements.courtSelect.value);
    if (!currentUser || selectedHour === null || !court) {
      elements.quote.textContent = "Select an available time to see your quote.";
      return;
    }

    elements.quote.textContent = "Calculating your quote…";
    try {
      const quote = await requestJSON(
        buildQuoteUrl(court.id, elements.dateInput.value, selectedHour, Number(elements.hoursSelect.value)),
      );
      if (requestNumber !== quoteRequestNumber) return;
      elements.quote.textContent = quoteSummary(quote);
      showMessage("");
    } catch (error) {
      if (requestNumber !== quoteRequestNumber) return;
      elements.quote.textContent = "Quote unavailable.";
      showMessage(error.message, "error");
    }
  }

  async function loadSlots() {
    if (!currentUser) {
      elements.slots.replaceChildren();
      selectedHour = null;
      updateBookButton();
      return;
    }
    const courtId = elements.courtSelect.value;
    const playDate = elements.dateInput.value;
    if (!courtId || !playDate) {
      elements.slots.replaceChildren();
      selectedHour = null;
      updateBookButton();
      return;
    }

    selectedHour = null;
    updateBookButton();
    void updateQuote();
    showSlotLoading();
    try {
      const data = await requestJSON(
        `/api/courts/${encodeURIComponent(courtId)}/slots?date=${encodeURIComponent(playDate)}`,
      );
      const fragment = document.createDocumentFragment();
      data.slots.forEach((slot) => {
        const button = document.createElement("button");
        button.type = "button";
        button.classList.add("slot-button", slot.available ? "available" : "booked");
        button.dataset.hour = String(slot.hour);
        button.textContent = slotLabel(slot.hour);
        button.disabled = !slot.available;
        button.setAttribute("aria-pressed", "false");
        if (slot.available) {
          button.addEventListener("click", () => {
            selectedHour = slot.hour;
            elements.slots.querySelectorAll(".slot-button.selected").forEach((selected) => {
              selected.classList.remove("selected");
              selected.setAttribute("aria-pressed", "false");
            });
            button.classList.add("selected");
            button.setAttribute("aria-pressed", "true");
            void updateQuote();
            updateBookButton();
          });
        }
        fragment.append(button);
      });
      elements.slots.replaceChildren(fragment);
    } catch (error) {
      const note = document.createElement("p");
      note.className = "empty-state";
      note.textContent = "Court times could not be loaded.";
      elements.slots.replaceChildren(note);
      showMessage(error.message, "error");
    }
  }

  function openBooking(courtId) {
    if (!currentUser) return;
    const court = courtById(courtId);
    if (!court) return;
    elements.courtSelect.value = String(court.id);
    elements.bookingTitle.textContent = `Book ${court.name}`;
    elements.bookingView.hidden = false;
    elements.dashboardView.hidden = true;
    setActiveNav("courts");
    showMessage("");
    void loadSlots();
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  async function loadMyBookings() {
    if (!currentUser) return;
    try {
      const data = await requestJSON("/api/bookings/mine");
      const bookings = Array.isArray(data.bookings) ? data.bookings : [];
      elements.bookingCount.textContent = String(bookings.length);
      const fragment = document.createDocumentFragment();
      if (bookings.length === 0) {
        const empty = document.createElement("li");
        empty.className = "empty-state";
        empty.textContent = "No bookings yet. Choose a court to plan your first game.";
        fragment.append(empty);
      }

      bookings.forEach((booking) => {
        const item = document.createElement("li");
        item.className = "booking-item";
        item.dataset.id = String(booking.id);
        const details = document.createElement("div");
        details.className = "booking-details";
        const title = document.createElement("h3");
        title.className = "booking-title";
        const court = courtById(booking.court_id);
        const sport = court ? court.sport : "Court";
        const endHour = Number(booking.start_hour) + Number(booking.hours);
        title.textContent = `${booking.court_name} · ${sport}`;
        const meta = document.createElement("p");
        meta.className = "booking-meta";
        meta.textContent = `${booking.play_date} · ${slotLabel(booking.start_hour)}–${slotLabel(endHour)} · ${booking.hours} ${booking.hours === 1 ? "hour" : "hours"}`;
        details.append(title, meta);

        const amount = document.createElement("strong");
        amount.className = "booking-amount";
        amount.textContent = formatRupees(booking.amount);
        const status = document.createElement("span");
        status.className = `booking-status ${booking.status}`;
        status.textContent = booking.status;
        item.append(details, amount, status);

        if (booking.status === "booked") {
          const cancelButton = document.createElement("button");
          cancelButton.type = "button";
          cancelButton.className = "cancel-btn";
          cancelButton.textContent = "Cancel";
          cancelButton.addEventListener("click", () => cancelBooking(booking.id, cancelButton));
          item.append(cancelButton);
        }
        fragment.append(item);
      });
      elements.bookings.replaceChildren(fragment);
    } catch (error) {
      if (error.status === 401) {
        setAnonymousView();
        showMessage("Your session has ended. Please log in again.", "error");
      } else {
        showMessage(`Could not load your bookings. ${error.message}`, "error");
      }
    }
  }

  async function cancelBooking(bookingId, button) {
    button.disabled = true;
    try {
      await requestJSON(`/api/bookings/${encodeURIComponent(bookingId)}/cancel`, { method: "POST" });
      showMessage(`Booking #${bookingId} cancelled.`);
      const updates = [loadMyBookings()];
      if (!elements.bookingView.hidden) updates.push(loadSlots());
      await Promise.all(updates);
    } catch (error) {
      button.disabled = false;
      showMessage(error.message, "error");
    }
  }

  elements.loginForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      const data = await requestJSON("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: elements.loginEmail.value, password: elements.loginPassword.value }),
      });
      setSignedInView(data.user);
      elements.loginForm.reset();
      showMessage(`Logged in as ${data.user.name}.`);
      await loadMyBookings();
    } catch (error) {
      showMessage(error.message, "error");
    }
  });

  elements.registerForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      const data = await requestJSON("/api/auth/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: elements.registerName.value,
          email: elements.registerEmail.value,
          password: elements.registerPassword.value,
        }),
      });
      setSignedInView(data.user);
      elements.registerForm.reset();
      showMessage(`Welcome, ${data.user.name}. Your account is ready.`);
      await loadMyBookings();
    } catch (error) {
      showMessage(error.message, "error");
    }
  });

  elements.logoutButton.addEventListener("click", async () => {
    try {
      await requestJSON("/api/auth/logout", { method: "POST" });
      setAnonymousView();
      showMessage("You have been logged out.");
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (error) {
      showMessage(error.message, "error");
    }
  });

  elements.backButton.addEventListener("click", () => showDashboardView("courts"));
  elements.dashboardNav.querySelectorAll("[data-nav-view]").forEach((button) => {
    button.addEventListener("click", () => {
      const destination = button.dataset.navView;
      showDashboardView(destination);
      if (destination === "bookings") {
        document.getElementById("my-bookings-title").scrollIntoView({ behavior: "smooth", block: "start" });
      } else if (destination === "courts") {
        document.getElementById("courts-preview").scrollIntoView({ behavior: "smooth", block: "start" });
      } else {
        window.scrollTo({ top: 0, behavior: "smooth" });
      }
    });
  });

  elements.courtSelect.addEventListener("change", () => {
    const court = courtById(elements.courtSelect.value);
    if (court) elements.bookingTitle.textContent = `Book ${court.name}`;
    showMessage("");
    void loadSlots();
  });
  elements.dateInput.addEventListener("change", () => {
    showMessage("");
    void loadSlots();
  });
  elements.hoursSelect.addEventListener("change", () => void updateQuote());

  elements.bookButton.addEventListener("click", async () => {
    const court = courtById(elements.courtSelect.value);
    if (!currentUser) {
      showMessage("Please log in before booking.", "error");
      return;
    }
    if (!court || selectedHour === null) {
      showMessage("Choose an available start time first.", "error");
      return;
    }
    elements.bookButton.disabled = true;
    try {
      const booking = await requestJSON("/api/bookings", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          court_id: court.id,
          date: elements.dateInput.value,
          start_hour: selectedHour,
          hours: Number(elements.hoursSelect.value),
        }),
      });
      selectedHour = null;
      showDashboardView("bookings");
      await loadMyBookings();
      showMessage(`Booked! Booking #${booking.id} – ${formatRupees(booking.amount)}`);
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (error) {
      showMessage(error.message, "error");
      updateBookButton();
    }
  });

  async function initializePage() {
    elements.dateInput.value = todayISO();
    elements.hoursSelect.value = "1";
    await loadCourts();
    try {
      const data = await requestJSON("/api/auth/me");
      setSignedInView(data.user);
      await loadMyBookings();
    } catch (error) {
      setAnonymousView();
      if (error.status !== 401) showMessage(error.message, "error");
    }
  }

  void initializePage();
})();
