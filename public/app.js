/**
 * The Overlap (PS 04: Talk About This) — Frontend Application Controller
 */
(function () {
  const state = {
    personAName: "Aarav",
    personBName: "Meera",
    personAInterests: ["Cricket", "Coffee", "Inception", "Indie Rock", "Python", "Hiking", "Chess", "Street Food"],
    personBInterests: ["Football", "Matcha", "Interstellar", "Lo-fi", "UI Design", "Camping", "Photography", "Ramen"],
    depthMode: "light", // 'light' | 'deep'
    visualTheme: localStorage.getItem("overlap_theme") || "light",
    viewMode: "grid", // 'grid' | 'deck'
    deckIndex: 0,
    bridgeFilter: "all",
    suggestions: [],
    personas: [],
    currentSession: null,
    engineUsed: "semantic-engine",
    roomCode: null,
    roomRole: "both", // 'both' | 'a' | 'b'
    eventSource: null,
    aiConfig: {
      useAi: sessionStorage.getItem("overlap_use_ai") === "1",
      apiKey: sessionStorage.getItem("overlap_ai_key") || "",
      provider: sessionStorage.getItem("overlap_ai_provider") || "auto",
    },
  };

  let constellation = null;
  let roomSyncTimer = null;
  let roomPollTimer = null;
  let lastRoomUpdatedAt = 0;

  const $ = (id) => document.getElementById(id);

  document.addEventListener("DOMContentLoaded", async () => {
    applyTheme(state.visualTheme);
    new window.OverlapVisuals.AmbientParticles($("particle-bg"));
    constellation = new window.OverlapVisuals.OverlapConstellation(
      $("overlap-canvas"),
      $("canvas-tooltip")
    );

    initHeroParallax();
    bindUIEvents();
    await Promise.all([loadSuggestions(), loadHistoryCount(), checkAiEnvStatus()]);

    // Check URL query params for room invite (?room=OVL-XXXX&role=b)
    const params = new URLSearchParams(window.location.search);
    const urlRoom = params.get("room");
    const urlRole = params.get("role");
    if (urlRole === "a" || urlRole === "b") {
      state.roomRole = urlRole;
    }
    if (urlRoom) {
      await joinRoom(urlRoom);
    } else {
      renderTags("a");
      renderTags("b");
      // Auto-run initial showcase after brief beat so the user immediately sees magic!
      setTimeout(() => runAnalysis({ showLoader: false, scrollToResults: false }), 250);
    }
  });

  function initHeroParallax() {
    const hero = document.querySelector(".hero-card");
    const orbit = document.querySelector(".venn-orbit");
    if (!hero || !orbit) return;
    hero.addEventListener("mousemove", (e) => {
      const r = hero.getBoundingClientRect();
      const dx = (e.clientX - r.left) / r.width - 0.5;
      const dy = (e.clientY - r.top) / r.height - 0.5;
      orbit.style.transform = `translate(${dx * 16}px, ${dy * 12}px) rotateX(${-dy * 8}deg) rotateY(${dx * 8}deg)`;
    });
    hero.addEventListener("mouseleave", () => {
      orbit.style.transform = "";
    });
  }

  function applyTheme(theme) {
    state.visualTheme = theme;
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem("overlap_theme", theme);
  }

  function applyDepthMode(depth) {
    state.depthMode = depth;
    document.documentElement.setAttribute("data-depth", depth);

    const seg = $("depth-segmented");
    seg.classList.toggle("is-deep", depth === "deep");
    seg.querySelectorAll(".depth-opt").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.depth === depth);
    });

    document.querySelectorAll("[data-switch-depth]").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.switchDepth === depth);
    });
  }

  function bindUIEvents() {
    $("btn-theme-toggle").addEventListener("click", () => {
      applyTheme(state.visualTheme === "light" ? "dark" : "light");
    });

    // Person names
    $("input-name-a").addEventListener("input", (e) => {
      state.personAName = e.target.value;
      scheduleRoomSync();
    });
    $("input-name-b").addEventListener("input", (e) => {
      state.personBName = e.target.value;
      scheduleRoomSync();
    });

    // Tag inputs + autocomplete
    setupTagInput("a");
    setupTagInput("b");

    // Depth toggles
    document.querySelectorAll(".depth-opt").forEach((btn) => {
      btn.addEventListener("click", () => {
        applyDepthMode(btn.dataset.depth);
        scheduleRoomSync();
      });
    });

    document.querySelectorAll("[data-switch-depth]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const next = btn.dataset.switchDepth;
        if (next === state.depthMode && state.currentSession) return;
        applyDepthMode(next);
        await runAnalysis({ showLoader: true, scrollToResults: false });
      });
    });

    // Discover & Remix buttons
    $("btn-discover").addEventListener("click", () => runAnalysis({ showLoader: true, scrollToResults: true }));
    $("btn-remix").addEventListener("click", () =>
      runAnalysis({ showLoader: true, scrollToResults: false, remixSeed: Math.floor(Math.random() * 999999) })
    );
    $("btn-swap-sides").addEventListener("click", loadRandomPersona);

    // Bridge filter tabs
    $("bridge-filters").querySelectorAll(".filter-chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        state.bridgeFilter = chip.dataset.filter;
        $("bridge-filters").querySelectorAll(".filter-chip").forEach((c) => c.classList.remove("active"));
        chip.classList.add("active");
        renderBridges();
      });
    });

    // View mode (Grid vs Focus Deck)
    document.querySelectorAll("[data-view]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.viewMode = btn.dataset.view;
        document.querySelectorAll("[data-view]").forEach((b) => b.classList.toggle("active", b === btn));
        $("starters-grid").classList.toggle("hidden", state.viewMode !== "grid");
        $("starters-deck-wrap").classList.toggle("hidden", state.viewMode !== "deck");
        if (state.viewMode === "deck") renderDeck();
      });
    });

    $("deck-prev").addEventListener("click", () => moveDeck(-1));
    $("deck-next").addEventListener("click", () => moveDeck(1));
    window.addEventListener("keydown", (e) => {
      if (state.viewMode === "deck" && !document.querySelector(".modal-backdrop:not(.hidden)")) {
        if (e.key === "ArrowLeft") moveDeck(-1);
        if (e.key === "ArrowRight") moveDeck(1);
      }
    });

    // Modals & Drawers
    $("btn-live-room").addEventListener("click", () => $("modal-room").classList.remove("hidden"));
    $("btn-ai-settings").addEventListener("click", openAiModal);
    $("btn-history").addEventListener("click", openHistoryDrawer);
    $("btn-keepsake").addEventListener("click", openKeepsakeModal);

    document.querySelectorAll(".close-modal").forEach((btn) => {
      btn.addEventListener("click", () => $(btn.dataset.close).classList.add("hidden"));
    });
    document.querySelectorAll(".modal-backdrop, .drawer-backdrop").forEach((backdrop) => {
      backdrop.addEventListener("click", (e) => {
        if (e.target === backdrop) backdrop.classList.add("hidden");
      });
    });

    // Room modal actions
    $("btn-create-room").addEventListener("click", createRoom);
    $("btn-join-room").addEventListener("click", () => {
      const code = $("input-join-code").value.trim();
      if (code) joinRoom(code);
    });
    $("btn-copy-room-link").addEventListener("click", copyRoomLink);
    $("btn-leave-room").addEventListener("click", leaveRoom);
    document.querySelectorAll(".role-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.roomRole = btn.dataset.role;
        updateRoleUI();
      });
    });

    // AI modal actions
    $("btn-save-ai").addEventListener("click", () => {
      state.aiConfig.provider = $("input-ai-provider").value;
      state.aiConfig.apiKey = $("input-ai-key").value.trim();
      state.aiConfig.useAi = $("chk-use-ai").checked;
      sessionStorage.setItem("overlap_ai_provider", state.aiConfig.provider);
      sessionStorage.setItem("overlap_ai_key", state.aiConfig.apiKey);
      sessionStorage.setItem("overlap_use_ai", state.aiConfig.useAi ? "1" : "0");
      $("modal-ai").classList.add("hidden");
      updateAiBadge();
      toast(state.aiConfig.useAi ? "AI Starter Studio enabled for this session" : "Using built-in Semantic Engine");
    });
    $("btn-clear-ai").addEventListener("click", () => {
      state.aiConfig = { useAi: false, apiKey: "", provider: "auto" };
      sessionStorage.removeItem("overlap_ai_provider");
      sessionStorage.removeItem("overlap_ai_key");
      sessionStorage.removeItem("overlap_use_ai");
      $("input-ai-key").value = "";
      $("chk-use-ai").checked = false;
      updateAiBadge();
      toast("AI key cleared from session memory");
    });

    // Keepsake copy
    $("btn-copy-summary").addEventListener("click", copyKeepsakeSummary);
  }

  function setupTagInput(side) {
    const input = $(`input-interest-${side}`);
    const btn = $(`btn-add-${side}`);
    const menu = $(`autocomplete-${side}`);

    const submit = (val) => {
      const text = (val !== undefined ? val : input.value).trim();
      if (!text) return;
      addInterest(side, text);
      input.value = "";
      menu.classList.add("hidden");
    };

    btn.addEventListener("click", () => submit());
    input.addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        submit();
      } else if (e.key === "Escape") {
        menu.classList.add("hidden");
      }
    });

    input.addEventListener("input", () => {
      const q = input.value.trim().toLowerCase();
      if (!q) {
        menu.classList.add("hidden");
        return;
      }
      const matches = state.suggestions
        .filter((s) => s.name.toLowerCase().includes(q) || s.domain_label.toLowerCase().includes(q))
        .slice(0, 7);

      if (!matches.length) {
        menu.classList.add("hidden");
        return;
      }
      menu.innerHTML = matches
        .map(
          (m) => `
          <div class="ac-item" data-val="${escapeAttr(m.name)}">
            <span>${escapeHtml(m.name)}</span>
            <span class="ac-cat">
              <span class="ac-dot" style="background:${m.accent}"></span>
              ${escapeHtml(m.domain_label)}
            </span>
          </div>`
        )
        .join("");
      menu.classList.remove("hidden");
      menu.querySelectorAll(".ac-item").forEach((el) => {
        el.addEventListener("mousedown", (ev) => {
          ev.preventDefault();
          submit(el.dataset.val);
        });
      });
    });

    input.addEventListener("blur", () => {
      setTimeout(() => menu.classList.add("hidden"), 150);
    });
  }

  function addInterest(side, raw) {
    const list = side === "a" ? state.personAInterests : state.personBInterests;
    const clean = raw.replace(/\s+/g, " ").trim();
    if (!clean) return;
    if (list.some((x) => x.toLowerCase() === clean.toLowerCase())) {
      toast(`"${clean}" is already in the list`);
      return;
    }
    if (list.length >= 20) {
      toast("Maximum 20 interests per person");
      return;
    }
    list.push(clean);
    renderTags(side);
    scheduleRoomSync();
  }

  function removeInterest(side, idx) {
    const list = side === "a" ? state.personAInterests : state.personBInterests;
    list.splice(idx, 1);
    renderTags(side);
    scheduleRoomSync();
  }

  function renderTags(side) {
    const list = side === "a" ? state.personAInterests : state.personBInterests;
    const container = $(`tags-${side}`);
    $(`count-${side}`).textContent = String(list.length);

    if (!list.length) {
      container.innerHTML = `<span class="muted">Add a few interests above or tap a quick chip below…</span>`;
    } else {
      container.innerHTML = list
        .map(
          (item, i) => `
          <span class="interest-tag">
            <span>${escapeHtml(item)}</span>
            <button type="button" aria-label="Remove ${escapeAttr(item)}" data-idx="${i}">✕</button>
          </span>`
        )
        .join("");
      container.querySelectorAll("button").forEach((b) => {
        b.addEventListener("click", () => removeInterest(side, Number(b.dataset.idx)));
      });
    }

    // Quick add chips excluding already selected
    const quickWrap = $(`quick-${side}`);
    const existing = new Set(list.map((x) => x.toLowerCase()));
    const picks = state.suggestions.filter((s) => !existing.has(s.name.toLowerCase())).slice(side === "a" ? 0 : 8, side === "a" ? 7 : 15);
    quickWrap.innerHTML = picks
      .map((s) => `<button type="button" class="quick-chip">+ ${escapeHtml(s.name)}</button>`)
      .join("");
    quickWrap.querySelectorAll(".quick-chip").forEach((chip, idx) => {
      chip.addEventListener("click", () => addInterest(side, picks[idx].name));
    });
  }

  async function loadSuggestions() {
    try {
      const res = await fetch("/api/suggestions");
      const data = await res.json();
      state.suggestions = data.suggestions || [];
      state.personas = data.personas || [];
      renderPersonaPills();
    } catch (e) {
      console.error(e);
    }
  }

  function renderPersonaPills() {
    const wrap = $("demo-persona-pills");
    wrap.innerHTML = state.personas
      .map((p) => `<button type="button" class="demo-pill" data-id="${p.id}">${escapeHtml(p.title)}</button>`)
      .join("");
    wrap.querySelectorAll(".demo-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        const p = state.personas.find((x) => x.id === btn.dataset.id);
        if (!p) return;
        applyPersona(p);
      });
    });
  }

  function loadRandomPersona() {
    if (!state.personas.length) return;
    const p = state.personas[Math.floor(Math.random() * state.personas.length)];
    applyPersona(p);
  }

  async function applyPersona(p) {
    state.personAName = p.person_a_name;
    state.personBName = p.person_b_name;
    state.personAInterests = [...p.person_a_interests];
    state.personBInterests = [...p.person_b_interests];
    $("input-name-a").value = state.personAName;
    $("input-name-b").value = state.personBName;
    renderTags("a");
    renderTags("b");
    scheduleRoomSync();
    await runAnalysis({ showLoader: true, scrollToResults: true });
  }

  async function runAnalysis({ showLoader = true, scrollToResults = true, remixSeed = null } = {}) {
    state.personAName = $("input-name-a").value.trim() || "Person A";
    state.personBName = $("input-name-b").value.trim() || "Person B";

    if (!state.personAInterests.length || !state.personBInterests.length) {
      toast("Add at least 1 interest for both people first!");
      return;
    }

    if (showLoader) {
      $("convergence-status").textContent =
        state.aiConfig.useAi && state.aiConfig.apiKey
          ? "Asking AI Studio to craft 10 bespoke starters…"
          : "Mapping semantic bridges & crafting 10 starters…";
      $("convergence-loader").classList.remove("hidden");
    }

    const startTime = performance.now();
    try {
      const payload = {
        person_a_name: state.personAName,
        person_b_name: state.personBName,
        person_a_interests: state.personAInterests,
        person_b_interests: state.personBInterests,
        depth_mode: state.depthMode,
        room_code: state.roomCode,
        use_ai: state.aiConfig.useAi,
        api_key: state.aiConfig.apiKey,
        provider: state.aiConfig.provider,
        remix_seed: remixSeed,
      };

      const res = await fetch("/api/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (!res.ok) {
        toast(data.error || "Could not analyze overlap");
        return;
      }

      // Let the convergence animation breathe for at least 550ms for dramatic polish
      const elapsed = performance.now() - startTime;
      if (showLoader && elapsed < 550) {
        await new Promise((r) => setTimeout(r, 550 - elapsed));
      }

      state.engineUsed = data.engine_used || "semantic-engine";
      renderSessionResults(data.session);
      await loadHistoryCount();

      if (scrollToResults) {
        $("results-stage").scrollIntoView({ behavior: "smooth", block: "start" });
      }
    } catch (err) {
      console.error(err);
      toast("Server error while analyzing overlap");
    } finally {
      $("convergence-loader").classList.add("hidden");
    }
  }

  function renderSessionResults(session) {
    state.currentSession = session;
    const analysis = session.analysis;

    $("results-stage").classList.remove("hidden");
    $("archetype-title").textContent = analysis.archetype.title;
    $("archetype-tagline").textContent = analysis.archetype.tagline;
    $("engine-badge").textContent = session.ai_enhanced
      ? `✦ AI Enhanced (${state.engineUsed})`
      : "Semantic Graph Engine";
    $("result-headline").textContent = `${session.person_a_name} & ${session.person_b_name}'s Common Ground`;
    $("legend-a").textContent = session.person_a_name;
    $("legend-b").textContent = session.person_b_name;

    animateCount($("stat-exact"), analysis.stats.exact_count);
    animateCount($("stat-related"), analysis.stats.related_count);
    animateCount($("stat-total"), analysis.stats.total_connections);

    // Animate radial SVG score ring
    const score = session.overlap_score;
    const circumference = 2 * Math.PI * 58; // 364.42
    const offset = circumference - (score / 100) * circumference;
    requestAnimationFrame(() => {
      $("score-ring-progress").style.strokeDashoffset = String(offset);
    });
    animateCount($("score-value"), score, "%");

    // Update Canvas Constellation
    constellation.setData(analysis);

    // Render Bridges & Categories
    renderBridges();
    renderCategoryBars();

    // Sync Depth Pills & Starters
    applyDepthMode(session.depth_mode);
    renderStarters();
    if (state.viewMode === "deck") renderDeck();
  }

  function animateCount(el, target, suffix = "") {
    const start = 0;
    const duration = 750;
    const t0 = performance.now();
    function step(now) {
      const p = Math.min((now - t0) / duration, 1);
      const eased = 1 - Math.pow(1 - p, 3);
      el.textContent = `${Math.round(start + (target - start) * eased)}${suffix}`;
      if (p < 1) requestAnimationFrame(step);
    }
    requestAnimationFrame(step);
  }

  function renderBridges() {
    if (!state.currentSession) return;
    const a = state.currentSession.analysis;
    let items = a.all_bridges || [];
    if (state.bridgeFilter === "exact") {
      items = a.exact_matches || [];
    } else if (state.bridgeFilter === "related") {
      items = [...(a.related_matches || []), ...(a.cross_matches || [])];
    }

    const list = $("bridges-list");
    if (!items.length) {
      list.innerHTML = `<p class="muted">No bridges in this filter yet — try adding more interests or viewing All!</p>`;
      return;
    }

    list.innerHTML = items
      .map((m) => {
        const badgeCls =
          m.type === "exact" ? "badge-exact" : m.type === "related" ? "badge-related" : "badge-cross";
        const badgeLbl = m.type === "exact" ? "Exact Match" : m.type === "related" ? "Related" : "Cross Spark";
        return `
          <div class="bridge-item">
            <div class="bridge-top">
              <span class="bridge-pair">${escapeHtml(m.a)} ↔ ${escapeHtml(m.b)}</span>
              <span class="bridge-badge ${badgeCls}">${badgeLbl}</span>
            </div>
            <p class="bridge-reason">${escapeHtml(m.reason)}</p>
          </div>`;
      })
      .join("");
  }

  function renderCategoryBars() {
    if (!state.currentSession) return;
    const cats = state.currentSession.analysis.shared_categories || [];
    const wrap = $("category-bars");
    if (!cats.length) {
      wrap.innerHTML = `<span class="muted">Add interests from recognizable categories to see shared DNA.</span>`;
      return;
    }
    wrap.innerHTML = cats
      .map(
        (c) => `
        <div class="cat-bar-row">
          <span title="${escapeAttr(c.label)}">${escapeHtml(c.label.split("&")[0].trim())}</span>
          <div class="cat-track">
            <div class="cat-fill" style="width:${Math.max(c.shared_strength, 8)}%; background:${c.accent}"></div>
          </div>
          <span>${c.shared_strength}%</span>
        </div>`
      )
      .join("");
  }

  function renderStarters() {
    if (!state.currentSession) return;
    const starters = state.currentSession.starters || [];
    const grid = $("starters-grid");
    grid.innerHTML = starters.map((s, idx) => buildStarterCardHTML(s, idx)).join("");
    bindStarterCardEvents(grid);
    updateProgressBar();
  }

  function buildStarterCardHTML(s, idx) {
    return `
      <article class="starter-card ${s.is_discussed ? "is-discussed" : ""}" style="--i:${idx}" data-idx="${idx}">
        <div class="starter-top">
          <div class="starter-num-group">
            <span class="starter-num">${String(idx + 1).padStart(2, "0")}</span>
            <span class="starter-vibe">${escapeHtml(s.vibe || "Icebreaker")}</span>
          </div>
          <span class="starter-anchor">${escapeHtml(s.anchor || "Overlap")}</span>
        </div>
        <p class="starter-prompt">${escapeHtml(s.prompt)}</p>
        <div class="starter-followup">${escapeHtml(s.follow_up || "")}</div>
        <div class="note-box ${s.note ? "" : "hidden"}" data-note-box="${idx}">
          <input type="text" value="${escapeAttr(s.note || "")}" placeholder="Jot down a quick memory or takeaway…" data-note-input="${idx}" />
          <button type="button" class="card-act-btn" data-save-note="${idx}">Save</button>
        </div>
        <div class="starter-actions">
          <div class="action-group">
            <button type="button" class="card-act-btn ${s.is_starred ? "starred" : ""}" data-star="${idx}">
              ${s.is_starred ? "★ Starred" : "☆ Star"}
            </button>
            <button type="button" class="card-act-btn ${s.is_discussed ? "discussed" : ""}" data-discuss="${idx}">
              ${s.is_discussed ? "✓ Talked About" : "Mark Talked"}
            </button>
            <button type="button" class="card-act-btn" data-toggle-note="${idx}">Note</button>
          </div>
          <button type="button" class="card-act-btn" data-copy="${idx}">Copy</button>
        </div>
      </article>`;
  }

  function bindStarterCardEvents(root) {
    // 3D subtle tilt on desktop hover
    root.querySelectorAll(".starter-card").forEach((card) => {
      card.addEventListener("mousemove", (e) => {
        const r = card.getBoundingClientRect();
        const x = (e.clientX - r.left) / r.width - 0.5;
        const y = (e.clientY - r.top) / r.height - 0.5;
        card.style.transform = `perspective(900px) rotateX(${-y * 4}deg) rotateY(${x * 4}deg) translateY(-3px)`;
      });
      card.addEventListener("mouseleave", () => {
        card.style.transform = "";
      });
    });

    root.querySelectorAll("[data-star]").forEach((btn) => {
      btn.addEventListener("click", () => toggleStarterFlag(Number(btn.dataset.star), "is_starred"));
    });
    root.querySelectorAll("[data-discuss]").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        toggleStarterFlag(Number(btn.dataset.discuss), "is_discussed", e.currentTarget);
      });
    });
    root.querySelectorAll("[data-toggle-note]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const idx = btn.dataset.toggleNote;
        const box = root.querySelector(`[data-note-box="${idx}"]`);
        box.classList.toggle("hidden");
        if (!box.classList.contains("hidden")) box.querySelector("input").focus();
      });
    });
    root.querySelectorAll("[data-save-note]").forEach((btn) => {
      btn.addEventListener("click", () => saveStarterNote(Number(btn.dataset.saveNote), root));
    });
    root.querySelectorAll("[data-copy]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const s = state.currentSession.starters[Number(btn.dataset.copy)];
        navigator.clipboard?.writeText(`${s.prompt}\n${s.follow_up || ""}`);
        toast("Conversation starter copied!");
      });
    });
  }

  async function toggleStarterFlag(idx, field, originEl = null) {
    if (!state.currentSession) return;
    const starter = state.currentSession.starters[idx];
    const nextVal = !starter[field];
    starter[field] = nextVal;

    if (field === "is_discussed" && nextVal && originEl) {
      spawnSparkleBurst(originEl);
    }

    renderStarters();
    if (state.viewMode === "deck") renderDeck();

    try {
      await fetch(`/api/sessions/${state.currentSession.id}/starters/${idx}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ [field]: nextVal }),
      });
    } catch (e) {
      console.error(e);
    }
  }

  async function saveStarterNote(idx, root) {
    if (!state.currentSession) return;
    const input = root.querySelector(`[data-note-input="${idx}"]`);
    const note = input.value.trim();
    state.currentSession.starters[idx].note = note;
    try {
      await fetch(`/api/sessions/${state.currentSession.id}/starters/${idx}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ note }),
      });
      toast("Note saved to database");
    } catch (e) {
      console.error(e);
    }
  }

  function updateProgressBar() {
    if (!state.currentSession) return;
    const discussed = state.currentSession.starters.filter((s) => s.is_discussed).length;
    $("progress-label").textContent = `${discussed} / 10 explored`;
    $("progress-bar-fill").style.width = `${(discussed / 10) * 100}%`;
  }

  function renderDeck() {
    if (!state.currentSession) return;
    const starters = state.currentSession.starters || [];
    if (!starters.length) return;
    state.deckIndex = (state.deckIndex + starters.length) % starters.length;
    const slot = $("deck-card-slot");
    slot.innerHTML = buildStarterCardHTML(starters[state.deckIndex], state.deckIndex);
    bindStarterCardEvents(slot);

    $("deck-dots").innerHTML = starters
      .map(
        (_, i) =>
          `<button type="button" class="deck-dot ${i === state.deckIndex ? "active" : ""}" data-dot="${i}" aria-label="Starter ${i + 1}"></button>`
      )
      .join("");
    $("deck-dots").querySelectorAll(".deck-dot").forEach((dot) => {
      dot.addEventListener("click", () => {
        state.deckIndex = Number(dot.dataset.dot);
        renderDeck();
      });
    });
  }

  function moveDeck(delta) {
    state.deckIndex += delta;
    renderDeck();
  }

  // Live Two-Device Room Sync
  async function createRoom() {
    try {
      const res = await fetch("/api/rooms", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          person_a_name: state.personAName,
          person_b_name: state.personBName,
          person_a_interests: state.personAInterests,
          person_b_interests: state.personBInterests,
          depth_mode: state.depthMode,
        }),
      });
      const data = await res.json();
      $("modal-room").classList.add("hidden");
      await connectToRoom(data.room);
      toast(`Room ${data.room.code} created! Share the invite link.`);
    } catch (e) {
      toast("Could not create room");
    }
  }

  async function joinRoom(code) {
    try {
      const res = await fetch(`/api/rooms/${encodeURIComponent(code.trim().toUpperCase())}`);
      if (!res.ok) {
        toast("Room not found — check the code");
        return;
      }
      const data = await res.json();
      $("modal-room").classList.add("hidden");
      await connectToRoom(data.room, data.session);
      toast(`Joined room ${data.room.code}`);
    } catch (e) {
      toast("Could not join room");
    }
  }

  async function connectToRoom(room, existingSession = null) {
    state.roomCode = room.code;
    applyRoomPayload(room);
    if (existingSession) renderSessionResults(existingSession);

    $("active-room-banner").classList.remove("hidden");
    $("banner-room-code").textContent = room.code;
    $("banner-room-meta").textContent = "Real-time SSE sync connected";
    $("room-nav-label").textContent = room.code;
    $("room-status-dot").classList.add("online");
    updateRoleUI();

    if (state.eventSource) state.eventSource.close();
    const es = new EventSource(`/api/rooms/${encodeURIComponent(room.code)}/stream`);
    state.eventSource = es;

    es.addEventListener("room_updated", (ev) => {
      const payload = JSON.parse(ev.data);
      applyRoomPayload(payload.room);
    });
    es.addEventListener("session_revealed", (ev) => {
      const payload = JSON.parse(ev.data);
      renderSessionResults(payload.session);
      toast("Overlap revealed in live room!");
    });

    if (roomPollTimer) clearInterval(roomPollTimer);
    roomPollTimer = setInterval(async () => {
      if (!state.roomCode || document.visibilityState !== "visible") return;
      try {
        const res = await fetch(`/api/rooms/${encodeURIComponent(state.roomCode)}`);
        if (!res.ok) return;
        const data = await res.json();
        if (data.room && data.room.updated_at !== lastRoomUpdatedAt) {
          applyRoomPayload(data.room);
          if (data.session && (!state.currentSession || state.currentSession.id !== data.session.id)) {
            renderSessionResults(data.session);
          }
        }
      } catch (e) {}
    }, 3000);
  }

  function applyRoomPayload(room) {
    lastRoomUpdatedAt = room.updated_at || 0;
    state.personAName = room.person_a_name;
    state.personBName = room.person_b_name;
    state.personAInterests = [...room.person_a_interests];
    state.personBInterests = [...room.person_b_interests];
    $("input-name-a").value = state.personAName;
    $("input-name-b").value = state.personBName;
    applyDepthMode(room.depth_mode);
    renderTags("a");
    renderTags("b");
  }

  function scheduleRoomSync() {
    if (!state.roomCode) return;
    clearTimeout(roomSyncTimer);
    roomSyncTimer = setTimeout(async () => {
      try {
        await fetch(`/api/rooms/${encodeURIComponent(state.roomCode)}`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            person_a_name: state.personAName,
            person_b_name: state.personBName,
            person_a_interests: state.personAInterests,
            person_b_interests: state.personBInterests,
            depth_mode: state.depthMode,
          }),
        });
      } catch (e) {
        console.error(e);
      }
    }, 300);
  }

  function updateRoleUI() {
    document.querySelectorAll(".role-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.role === state.roomRole);
    });
    $("card-person-a").classList.toggle("locked", state.roomRole === "b");
    $("card-person-b").classList.toggle("locked", state.roomRole === "a");
  }

  function copyRoomLink() {
    if (!state.roomCode) return;
    const url = `${window.location.origin}/?room=${state.roomCode}&role=b`;
    navigator.clipboard?.writeText(url);
    toast("Invite link copied for Person B!");
  }

  function leaveRoom() {
    if (state.eventSource) {
      state.eventSource.close();
      state.eventSource = null;
    }
    if (roomPollTimer) {
      clearInterval(roomPollTimer);
      roomPollTimer = null;
    }
    state.roomCode = null;
    state.roomRole = "both";
    updateRoleUI();
    $("active-room-banner").classList.add("hidden");
    $("room-nav-label").textContent = "Live Room";
    $("room-status-dot").classList.remove("online");
    window.history.replaceState({}, "", "/");
  }

  // History Drawer
  async function loadHistoryCount() {
    try {
      const res = await fetch("/api/sessions?limit=30");
      const data = await res.json();
      $("history-count").textContent = String((data.sessions || []).length);
      return data.sessions || [];
    } catch (e) {
      return [];
    }
  }

  async function openHistoryDrawer() {
    $("drawer-history").classList.remove("hidden");
    const sessions = await loadHistoryCount();
    const list = $("history-list");
    if (!sessions.length) {
      list.innerHTML = `<p class="muted">No saved sessions yet.</p>`;
      return;
    }
    list.innerHTML = sessions
      .map(
        (s) => `
        <div class="history-item">
          <div class="history-top">
            <strong>${escapeHtml(s.person_a_name)} & ${escapeHtml(s.person_b_name)}</strong>
            <span class="history-score">${s.overlap_score}%</span>
          </div>
          <div class="history-meta">
            ${s.depth_mode.toUpperCase()} mode · ${s.exact_count} exact · ${s.related_count} related · ${s.discussed_count}/10 talked
          </div>
          <div class="history-btns">
            <button type="button" class="ghost-btn" data-load-session="${s.id}">Open</button>
            <button type="button" class="ghost-btn danger" data-del-session="${s.id}">Delete</button>
          </div>
        </div>`
      )
      .join("");

    list.querySelectorAll("[data-load-session]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const res = await fetch(`/api/sessions/${btn.dataset.loadSession}`);
        const data = await res.json();
        if (data.session) {
          state.personAName = data.session.person_a_name;
          state.personBName = data.session.person_b_name;
          state.personAInterests = [...data.session.person_a_interests];
          state.personBInterests = [...data.session.person_b_interests];
          $("input-name-a").value = state.personAName;
          $("input-name-b").value = state.personBName;
          renderTags("a");
          renderTags("b");
          renderSessionResults(data.session);
          $("drawer-history").classList.add("hidden");
        }
      });
    });

    list.querySelectorAll("[data-del-session]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await fetch(`/api/sessions/${btn.dataset.delSession}`, { method: "DELETE" });
        openHistoryDrawer();
      });
    });
  }

  // AI Studio
  async function checkAiEnvStatus() {
    try {
      const res = await fetch("/api/ai/status");
      const data = await res.json();
      if (data.env_configured && !sessionStorage.getItem("overlap_use_ai")) {
        state.aiConfig.useAi = true;
      }
      updateAiBadge();
    } catch (e) {}
  }

  function openAiModal() {
    $("input-ai-provider").value = state.aiConfig.provider;
    $("input-ai-key").value = state.aiConfig.apiKey;
    $("chk-use-ai").checked = state.aiConfig.useAi;
    $("modal-ai").classList.remove("hidden");
  }

  function updateAiBadge() {
    $("ai-nav-label").textContent = state.aiConfig.useAi ? "AI Active ✦" : "AI Studio";
  }

  // Keepsake Modal
  function openKeepsakeModal() {
    if (!state.currentSession) return;
    const s = state.currentSession;
    const a = s.analysis;
    const starred = s.starters.filter((x) => x.is_starred);
    const topBridges = (a.all_bridges || []).slice(0, 6);

    $("keepsake-preview").innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <span style="font-size:.72rem;letter-spacing:.14em;font-weight:800;opacity:.85;">THE OVERLAP · PS 04 KEEPSAKE</span>
        <strong style="font-size:1.3rem;">${s.overlap_score}% Match</strong>
      </div>
      <h2 style="margin:0;font-family:var(--font-serif);font-size:1.75rem;">${escapeHtml(s.person_a_name)} × ${escapeHtml(s.person_b_name)}</h2>
      <p style="margin:0;opacity:.9;font-size:.92rem;"><strong>${escapeHtml(a.archetype.title)}:</strong> ${escapeHtml(a.archetype.tagline)}</p>
      <div class="keepsake-chips">
        ${topBridges.map((b) => `<span class="keepsake-chip">${escapeHtml(b.a)} ↔ ${escapeHtml(b.b)}</span>`).join("")}
      </div>
      <div style="background:rgba(255,255,255,.12);padding:12px 14px;border-radius:14px;font-size:.86rem;">
        <strong>${starred.length ? "Starred Highlight:" : "Featured Starter:"}</strong><br/>
        ${escapeHtml((starred[0] || s.starters[0]).prompt)}
      </div>
    `;
    $("modal-keepsake").classList.remove("hidden");
  }

  function copyKeepsakeSummary() {
    if (!state.currentSession) return;
    const s = state.currentSession;
    const lines = [
      `The Overlap — ${s.person_a_name} & ${s.person_b_name} (${s.overlap_score}% · ${s.analysis.archetype.title})`,
      `Overlaps: ${s.analysis.all_bridges.map((b) => `${b.a} <-> ${b.b}`).join(", ")}`,
      "",
      "Top Conversation Starters:",
      ...s.starters.slice(0, 5).map((st, i) => `${i + 1}. ${st.prompt}`),
    ];
    navigator.clipboard?.writeText(lines.join("\n"));
    toast("Keepsake summary copied!");
  }

  // Micro-celebration sparkle burst
  function spawnSparkleBurst(el) {
    const rect = el.getBoundingClientRect();
    const cx = rect.left + rect.width / 2;
    const cy = rect.top + rect.height / 2;
    const colors = ["#4F46E5", "#EC4899", "#10B981", "#F59E0B"];
    for (let i = 0; i < 12; i++) {
      const dot = document.createElement("span");
      const angle = (Math.PI * 2 * i) / 12;
      const dist = 24 + Math.random() * 24;
      dot.style.cssText = `
        position:fixed; left:${cx}px; top:${cy}px; width:6px; height:6px;
        border-radius:50%; pointer-events:none; z-index:200;
        background:${colors[i % colors.length]};
        transition: transform 0.55s cubic-bezier(0.22,1,0.36,1), opacity 0.55s;
      `;
      document.body.appendChild(dot);
      requestAnimationFrame(() => {
        dot.style.transform = `translate(${Math.cos(angle) * dist}px, ${Math.sin(angle) * dist}px) scale(0.2)`;
        dot.style.opacity = "0";
      });
      setTimeout(() => dot.remove(), 600);
    }
  }

  function toast(msg) {
    const el = document.createElement("div");
    el.className = "toast";
    el.textContent = msg;
    $("toast-container").appendChild(el);
    setTimeout(() => el.remove(), 3200);
  }

  function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, (c) => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;",
    }[c]));
  }

  function escapeAttr(s) {
    return escapeHtml(s);
  }
})();
