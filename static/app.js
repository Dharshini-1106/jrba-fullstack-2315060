// AI-assisted plain JavaScript UI: API responses and user-provided text use DOM text APIs only.
(() => {
  "use strict";

  const elements = {
    loginForm: document.getElementById("login-form"),
    loginEmail: document.getElementById("login-email"),
    loginPassword: document.getElementById("login-password"),
    registerForm: document.getElementById("register-form"),
    registerName: document.getElementById("reg-name"),
    registerEmail: document.getElementById("reg-email"),
    registerPassword: document.getElementById("reg-password"),
    courtSelect: document.getElementById("court-select"),
    dateInput: document.getElementById("date-input"),
    hoursSelect: document.getElementById("hours-select"),
    userInfo: document.getElementById("user-info"),
    logoutButton: document.getElementById("logout-btn"),
    slots: document.getElementById("slots"),
    message: document.getElementById("message"),
    quote: document.getElementById("quote"),
    bookings: document.getElementById("my-bookings"),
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
        if (detailText) {
          message = message ? `${message}: ${detailText}` : detailText;
        }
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

  function setAnonymousView() {
    currentUser = null;
    elements.userInfo.hidden = true;
    elements.userInfo.textContent = "";
    elements.logoutButton.hidden = true;
    elements.loginForm.hidden = false;
    elements.registerForm.hidden = false;
    renderSignedOutBookings();
    updateBookButton();
  }

  function setSignedInView(user) {
    currentUser = user;
    elements.userInfo.textContent = `Logged in as ${user.name}`;
    elements.userInfo.hidden = false;
    elements.logoutButton.hidden = false;
    elements.loginForm.hidden = true;
    elements.registerForm.hidden = true;
    updateBookButton();
  }

  function renderSignedOutBookings() {
    const item = document.createElement("li");
    item.className = "empty-state";
    item.textContent = "Log in to see your bookings.";
    elements.bookings.replaceChildren(item);
  }

  function selectedCourt() {
    return courts.find((court) => String(court.id) === elements.courtSelect.value) || null;
  }

  function updateBookButton() {
    elements.bookButton.disabled = selectedHour === null || !selectedCourt();
  }

  async function updateQuote() {
    const thisQuoteRequest = ++quoteRequestNumber;
    const court = selectedCourt();
    if (selectedHour === null || !court) {
      elements.quote.textContent = "Choose a slot to see the server's price quote.";
      return;
    }

    const hours = Number(elements.hoursSelect.value);
    elements.quote.textContent = "Loading quote…";
    try {
      const quote = await requestJSON(
        buildQuoteUrl(court.id, elements.dateInput.value, selectedHour, hours),
      );
      if (thisQuoteRequest !== quoteRequestNumber) {
        return;
      }
      elements.quote.textContent = quoteSummary(quote);
      showMessage("");
    } catch (error) {
      if (thisQuoteRequest !== quoteRequestNumber) {
        return;
      }
      elements.quote.textContent = "Quote unavailable.";
      showMessage(error.message, "error");
    }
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
      await loadSlots();
      updateQuote();
    } catch (error) {
      const option = document.createElement("option");
      option.value = "";
      option.textContent = "Courts could not be loaded";
      elements.courtSelect.replaceChildren(option);
      showMessage(error.message, "error");
    }
  }

  function showSlotLoading() {
    const note = document.createElement("p");
    note.className = "loading-note";
    note.textContent = "Loading…";
    elements.slots.replaceChildren(note);
  }

  async function loadSlots() {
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
    updateQuote();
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

  async function loadMyBookings() {
    if (!currentUser) {
      renderSignedOutBookings();
      return;
    }
    try {
      const data = await requestJSON("/api/bookings/mine");
      const fragment = document.createDocumentFragment();
      if (!Array.isArray(data.bookings) || data.bookings.length === 0) {
        const item = document.createElement("li");
        item.className = "empty-state";
        item.textContent = "You do not have any bookings yet.";
        fragment.append(item);
      } else {
        data.bookings.forEach((booking) => {
          const item = document.createElement("li");
          item.className = "booking-item";
          item.dataset.id = String(booking.id);

          const details = document.createElement("div");
          details.className = "booking-details";
          const title = document.createElement("span");
          title.className = "booking-title";
          title.textContent = `${booking.court_name} · ${booking.play_date} · ${slotLabel(booking.start_hour)} for ${booking.hours} ${booking.hours === 1 ? "hour" : "hours"}`;
          const meta = document.createElement("span");
          meta.className = "booking-meta";
          meta.textContent = `${formatRupees(booking.amount)} · ${booking.status}`;
          details.append(title, meta);
          item.append(details);

          if (booking.status === "booked") {
            const cancelButton = document.createElement("button");
            cancelButton.type = "button";
            cancelButton.className = "cancel-btn";
            cancelButton.textContent = "Cancel";
            cancelButton.addEventListener("click", () => cancelBooking(booking.id, cancelButton));
            item.append(cancelButton);
          } else {
            const status = document.createElement("span");
            status.className = "booking-status";
            status.textContent = booking.status;
            item.append(status);
          }
          fragment.append(item);
        });
      }
      elements.bookings.replaceChildren(fragment);
    } catch (error) {
      if (error.status === 401) {
        setAnonymousView();
        showMessage("Your session has ended. Log in again to see your bookings.", "error");
      } else {
        showMessage(`Could not load your bookings. ${error.message}`, "error");
      }
    }
  }

  async function loadSession() {
    try {
      const data = await requestJSON("/api/auth/me");
      setSignedInView(data.user);
      await loadMyBookings();
    } catch (error) {
      setAnonymousView();
      if (error.status !== 401) {
        showMessage(error.message, "error");
      }
    }
  }

  async function cancelBooking(bookingId, button) {
    button.disabled = true;
    try {
      await requestJSON(`/api/bookings/${encodeURIComponent(bookingId)}/cancel`, { method: "POST" });
      showMessage(`Booking #${bookingId} cancelled.`);
      await Promise.all([loadSlots(), loadMyBookings()]);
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
        body: JSON.stringify({
          email: elements.loginEmail.value,
          password: elements.loginPassword.value,
        }),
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
    } catch (error) {
      showMessage(error.message, "error");
    }
  });

  elements.courtSelect.addEventListener("change", () => {
    showMessage("");
    void loadSlots();
    updateQuote();
  });
  elements.dateInput.addEventListener("change", () => {
    showMessage("");
    void loadSlots();
  });
  elements.hoursSelect.addEventListener("change", updateQuote);

  elements.bookButton.addEventListener("click", async () => {
    const court = selectedCourt();
    if (!currentUser) {
      showMessage("Log in or create an account before booking.", "error");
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
      elements.quote.textContent = `Server-confirmed booking total: ${formatRupees(booking.amount)}.`;
      showMessage(`Booked! Booking #${booking.id} – ${formatRupees(booking.amount)}`);
      selectedHour = null;
      updateBookButton();
      await Promise.all([loadSlots(), loadMyBookings()]);
    } catch (error) {
      showMessage(error.message, "error");
      updateBookButton();
    }
  });

  // AI-assisted startup sequence follows the Task 3 load order and session check.
  async function initializePage() {
    elements.dateInput.value = todayISO();
    elements.hoursSelect.value = "1";
    await loadCourts();
    await loadSession();
    updateBookButton();
  }

  void initializePage();
})();
