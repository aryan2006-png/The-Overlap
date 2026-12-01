/**
 * Ambient background particles + Interactive Overlap Venn Constellation Canvas
 */
(function () {
  class AmbientParticles {
    constructor(canvas) {
      this.canvas = canvas;
      this.ctx = canvas.getContext("2d");
      this.particles = [];
      this.mouse = { x: 0.5, y: 0.5 };
      this.resize();
      window.addEventListener("resize", () => this.resize());
      window.addEventListener("mousemove", (e) => {
        this.mouse.x = e.clientX / Math.max(window.innerWidth, 1);
        this.mouse.y = e.clientY / Math.max(window.innerHeight, 1);
      });
      this.init();
      this.loop();
    }

    resize() {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      this.w = window.innerWidth;
      this.h = window.innerHeight;
      this.canvas.width = this.w * dpr;
      this.canvas.height = this.h * dpr;
      this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }

    init() {
      const count = 34;
      this.particles = Array.from({ length: count }, () => ({
        x: Math.random() * this.w,
        y: Math.random() * this.h,
        r: 1.2 + Math.random() * 2.4,
        vx: (Math.random() - 0.5) * 0.28,
        vy: (Math.random() - 0.5) * 0.28,
        alpha: 0.12 + Math.random() * 0.28,
      }));
    }

    loop() {
      const { ctx, w, h } = this;
      ctx.clearRect(0, 0, w, h);
      const isDark = document.documentElement.getAttribute("data-theme") === "dark";
      const baseColor = isDark ? "167, 139, 250" : "79, 70, 229";

      const px = (this.mouse.x - 0.5) * 14;
      const py = (this.mouse.y - 0.5) * 14;

      for (const p of this.particles) {
        p.x += p.vx;
        p.y += p.vy;
        if (p.x < -10) p.x = w + 10;
        if (p.x > w + 10) p.x = -10;
        if (p.y < -10) p.y = h + 10;
        if (p.y > h + 10) p.y = -10;

        ctx.beginPath();
        ctx.arc(p.x + px * 0.3, p.y + py * 0.3, p.r, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(${baseColor}, ${p.alpha})`;
        ctx.fill();
      }
      requestAnimationFrame(() => this.loop());
    }
  }

  class OverlapConstellation {
    constructor(canvas, tooltipEl) {
      this.canvas = canvas;
      this.ctx = canvas.getContext("2d");
      this.tooltip = tooltipEl;
      this.nodes = [];
      this.edges = [];
      this.hoveredNode = null;
      this.hoveredEdge = null;
      this.dragNode = null;
      this.t = 0;
      this.analysis = null;

      this.resize();
      window.addEventListener("resize", () => {
        this.resize();
        if (this.analysis) this.layout(this.analysis);
      });

      this._bindEvents();
      this.animate();
    }

    resize() {
      const rect = this.canvas.parentElement.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      this.w = Math.max(rect.width, 320);
      this.h = Math.max(rect.height, 360);
      this.canvas.width = this.w * dpr;
      this.canvas.height = this.h * dpr;
      this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }

    setData(analysis) {
      this.analysis = analysis;
      this.resize();
      this.layout(analysis);
    }

    layout(analysis) {
      const w = this.w;
      const h = this.h;
      const cy = h * 0.5;
      const cxA = w * 0.32;
      const cxB = w * 0.68;

      this.nodes = [];
      this.edges = [];

      const exactSetA = new Set(analysis.exact_matches.map((m) => m.a));
      const exactSetB = new Set(analysis.exact_matches.map((m) => m.b));
      const relatedSetA = new Set([...analysis.related_matches, ...analysis.cross_matches].map((m) => m.a));
      const relatedSetB = new Set([...analysis.related_matches, ...analysis.cross_matches].map((m) => m.b));

      const nodeMapA = new Map();
      const nodeMapB = new Map();

      const aItems = analysis.person_a.items || [];
      const bItems = analysis.person_b.items || [];

      // Position Person A items
      aItems.forEach((item, idx) => {
        const isExact = exactSetA.has(item.raw);
        const isRel = relatedSetA.has(item.raw);
        const total = Math.max(aItems.length, 1);
        const frac = (idx + 0.5) / total;
        const angle = -Math.PI * 0.42 + frac * Math.PI * 0.84;

        let tx, ty;
        if (isExact) {
          const exIdx = analysis.exact_matches.findIndex((m) => m.a === item.raw);
          const exTotal = Math.max(analysis.exact_matches.length, 1);
          tx = w * 0.5;
          ty = h * 0.24 + ((exIdx + 0.5) / exTotal) * (h * 0.52);
        } else if (isRel) {
          tx = w * 0.41 + Math.cos(angle) * 26;
          ty = cy + Math.sin(angle) * (h * 0.33);
        } else {
          tx = cxA - Math.cos(angle) * (w * 0.17) - 24;
          ty = cy + Math.sin(angle) * (h * 0.34);
        }

        const node = {
          id: `a-${item.raw}`,
          side: isExact ? "overlap" : "a",
          label: item.raw,
          domain: item.domain_label,
          accent: item.accent,
          x: w * 0.2,
          y: cy,
          tx: clamp(tx, 58, w - 58),
          ty: clamp(ty, 42, h - 42),
          r: isExact ? 22 : isRel ? 18 : 14,
          phase: idx * 0.9,
          isExact,
          isRel,
        };
        this.nodes.push(node);
        nodeMapA.set(item.raw, node);
      });

      // Position Person B items (skip duplicate node for exact matches — merge into center!)
      bItems.forEach((item, idx) => {
        if (exactSetB.has(item.raw)) {
          const match = analysis.exact_matches.find((m) => m.b === item.raw);
          if (match && nodeMapA.has(match.a)) {
            nodeMapB.set(item.raw, nodeMapA.get(match.a));
            return;
          }
        }
        const isRel = relatedSetB.has(item.raw);
        const total = Math.max(bItems.length, 1);
        const frac = (idx + 0.5) / total;
        const angle = -Math.PI * 0.42 + frac * Math.PI * 0.84;

        let tx, ty;
        if (isRel) {
          tx = w * 0.59 - Math.cos(angle) * 26;
          ty = cy + Math.sin(angle) * (h * 0.33);
        } else {
          tx = cxB + Math.cos(angle) * (w * 0.17) + 24;
          ty = cy + Math.sin(angle) * (h * 0.34);
        }

        const node = {
          id: `b-${item.raw}`,
          side: "b",
          label: item.raw,
          domain: item.domain_label,
          accent: item.accent,
          x: w * 0.8,
          y: cy,
          tx: clamp(tx, 58, w - 58),
          ty: clamp(ty, 42, h - 42),
          r: isRel ? 18 : 14,
          phase: idx * 1.1 + 2,
          isExact: false,
          isRel,
        };
        this.nodes.push(node);
        nodeMapB.set(item.raw, node);
      });

      // Create edges for related & cross matches
      [...analysis.related_matches, ...analysis.cross_matches].forEach((m, idx) => {
        const na = nodeMapA.get(m.a);
        const nb = nodeMapB.get(m.b);
        if (na && nb && na !== nb) {
          this.edges.push({
            from: na,
            to: nb,
            type: m.type,
            label: m.bridge_label || m.category,
            reason: m.reason,
            accent: m.accent || "#7C3AED",
            pulseOffset: idx * 0.35,
          });
        }
      });
    }

    _bindEvents() {
      const getPos = (e) => {
        const rect = this.canvas.getBoundingClientRect();
        return { x: e.clientX - rect.left, y: e.clientY - rect.top };
      };

      this.canvas.addEventListener("mousedown", (e) => {
        const pos = getPos(e);
        const hit = this._findNode(pos.x, pos.y);
        if (hit) {
          this.dragNode = hit;
          this.canvas.style.cursor = "grabbing";
        }
      });

      window.addEventListener("mouseup", () => {
        this.dragNode = null;
        this.canvas.style.cursor = this.hoveredNode ? "pointer" : "grab";
      });

      this.canvas.addEventListener("mousemove", (e) => {
        const pos = getPos(e);
        if (this.dragNode) {
          this.dragNode.tx = clamp(pos.x, 48, this.w - 48);
          this.dragNode.ty = clamp(pos.y, 38, this.h - 38);
          this.dragNode.x = this.dragNode.tx;
          this.dragNode.y = this.dragNode.ty;
          return;
        }

        const hitNode = this._findNode(pos.x, pos.y);
        const hitEdge = hitNode ? null : this._findEdge(pos.x, pos.y);
        this.hoveredNode = hitNode;
        this.hoveredEdge = hitEdge;
        this.canvas.style.cursor = hitNode || hitEdge ? "pointer" : "grab";

        if (hitNode) {
          const role =
            hitNode.side === "overlap"
              ? "Exact Shared Match"
              : hitNode.side === "a"
              ? `${this.analysis?.person_a?.name || "Person A"}`
              : `${this.analysis?.person_b?.name || "Person B"}`;
          this._showTooltip(
            pos.x,
            pos.y,
            `<strong>${escapeHtml(hitNode.label)}</strong><br><span style="opacity:.75">${escapeHtml(role)} · ${escapeHtml(hitNode.domain)}</span>`
          );
        } else if (hitEdge) {
          this._showTooltip(
            pos.x,
            pos.y,
            `<strong>${escapeHtml(hitEdge.label)}</strong><br><span style="opacity:.8">${escapeHtml(hitEdge.reason)}</span>`
          );
        } else {
          this.tooltip.classList.add("hidden");
        }
      });

      this.canvas.addEventListener("mouseleave", () => {
        this.hoveredNode = null;
        this.hoveredEdge = null;
        this.tooltip.classList.add("hidden");
      });
    }

    _showTooltip(x, y, html) {
      this.tooltip.innerHTML = html;
      this.tooltip.classList.remove("hidden");
      const left = Math.min(Math.max(x + 14, 10), this.w - 240);
      const top = Math.min(Math.max(y - 12, 10), this.h - 85);
      this.tooltip.style.left = `${left}px`;
      this.tooltip.style.top = `${top}px`;
    }

    _findNode(x, y) {
      for (let i = this.nodes.length - 1; i >= 0; i--) {
        const n = this.nodes[i];
        const dx = x - n.x;
        const dy = y - n.y;
        if (dx * dx + dy * dy <= (n.r + 8) * (n.r + 8)) return n;
      }
      return null;
    }

    _findEdge(x, y) {
      for (const edge of this.edges) {
        const mx = (edge.from.x + edge.to.x) / 2;
        const my = (edge.from.y + edge.to.y) / 2 - 22;
        const dx = x - mx;
        const dy = y - my;
        if (dx * dx + dy * dy <= 34 * 34) return edge;
      }
      return null;
    }

    animate() {
      this.t += 0.018;
      this.draw();
      requestAnimationFrame(() => this.animate());
    }

    draw() {
      const { ctx, w, h, t } = this;
      ctx.clearRect(0, 0, w, h);
      const isDark = document.documentElement.getAttribute("data-theme") === "dark";

      // Draw soft interlocking Venn zones
      const vennR = Math.min(w * 0.25, h * 0.42);
      const leftX = w * 0.39;
      const rightX = w * 0.61;
      const cy = h * 0.5;

      ctx.save();
      // Left Venn Circle
      ctx.beginPath();
      ctx.arc(leftX, cy, vennR, 0, Math.PI * 2);
      ctx.fillStyle = isDark ? "rgba(129, 140, 248, 0.08)" : "rgba(79, 70, 229, 0.055)";
      ctx.fill();
      ctx.strokeStyle = isDark ? "rgba(129, 140, 248, 0.24)" : "rgba(79, 70, 229, 0.16)";
      ctx.lineWidth = 1.5;
      ctx.stroke();

      // Right Venn Circle
      ctx.beginPath();
      ctx.arc(rightX, cy, vennR, 0, Math.PI * 2);
      ctx.fillStyle = isDark ? "rgba(251, 113, 133, 0.08)" : "rgba(225, 29, 72, 0.05)";
      ctx.fill();
      ctx.strokeStyle = isDark ? "rgba(251, 113, 133, 0.24)" : "rgba(225, 29, 72, 0.16)";
      ctx.stroke();
      ctx.restore();

      // Draw edges with traveling pulse dots
      for (const edge of this.edges) {
        const a = edge.from;
        const b = edge.to;
        const cpX = (a.x + b.x) / 2;
        const cpY = (a.y + b.y) / 2 - 26;
        const isHighlighted =
          this.hoveredEdge === edge ||
          this.hoveredNode === a ||
          this.hoveredNode === b;
        const dimmed = (this.hoveredNode || this.hoveredEdge) && !isHighlighted;

        ctx.save();
        ctx.beginPath();
        ctx.moveTo(a.x, a.y);
        ctx.quadraticCurveTo(cpX, cpY, b.x, b.y);
        ctx.strokeStyle = edge.type === "cross" ? "rgba(217, 119, 6, 0.55)" : "rgba(124, 58, 237, 0.55)";
        ctx.globalAlpha = dimmed ? 0.16 : isHighlighted ? 0.95 : 0.6;
        ctx.lineWidth = isHighlighted ? 3 : 2;
        if (edge.type === "cross") ctx.setLineDash([5, 5]);
        ctx.stroke();
        ctx.setLineDash([]);

        // Traveling spark along bezier
        const u = (t * 0.35 + edge.pulseOffset) % 1;
        const sx = (1 - u) * (1 - u) * a.x + 2 * (1 - u) * u * cpX + u * u * b.x;
        const sy = (1 - u) * (1 - u) * a.y + 2 * (1 - u) * u * cpY + u * u * b.y;
        ctx.beginPath();
        ctx.arc(sx, sy, isHighlighted ? 4.2 : 3, 0, Math.PI * 2);
        ctx.fillStyle = isDark ? "#FDE68A" : "#7C3AED";
        ctx.fill();

        // Midpoint pill
        const mx = 0.25 * a.x + 0.5 * cpX + 0.25 * b.x;
        const my = 0.25 * a.y + 0.5 * cpY + 0.25 * b.y;
        ctx.font = "700 10px 'Plus Jakarta Sans', sans-serif";
        const shortLbl = edge.label.split("·")[0].trim();
        const tw = ctx.measureText(shortLbl).width + 14;
        ctx.fillStyle = isDark ? "rgba(22, 20, 38, 0.92)" : "rgba(255, 255, 255, 0.92)";
        roundRect(ctx, mx - tw / 2, my - 10, tw, 20, 10);
        ctx.fill();
        ctx.strokeStyle = isDark ? "rgba(167, 139, 250, 0.35)" : "rgba(124, 58, 237, 0.25)";
        ctx.lineWidth = 1;
        ctx.stroke();
        ctx.fillStyle = isDark ? "#DDD6FE" : "#5B21B6";
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText(shortLbl, mx, my);
        ctx.restore();
      }

      // Update & draw nodes
      for (const n of this.nodes) {
        if (this.dragNode !== n) {
          const floatX = Math.sin(t + n.phase) * 3.5;
          const floatY = Math.cos(t * 0.9 + n.phase) * 4.5;
          n.x += (n.tx + floatX - n.x) * 0.1;
          n.y += (n.ty + floatY - n.y) * 0.1;
        }

        const isHovered = this.hoveredNode === n;
        const connectedToHover =
          this.hoveredNode &&
          this.edges.some(
            (e) =>
              (e.from === this.hoveredNode && e.to === n) ||
              (e.to === this.hoveredNode && e.from === n)
          );
        const dimmed =
          this.hoveredNode && !isHovered && !connectedToHover;

        ctx.save();
        ctx.globalAlpha = dimmed ? 0.25 : 1;

        // Halo for exact/related
        if (n.isExact || n.isRel || isHovered) {
          ctx.beginPath();
          ctx.arc(n.x, n.y, n.r + (isHovered ? 10 : 6), 0, Math.PI * 2);
          ctx.fillStyle = n.isExact
            ? "rgba(16, 185, 129, 0.2)"
            : n.side === "a"
            ? "rgba(79, 70, 229, 0.16)"
            : "rgba(225, 29, 72, 0.16)";
          ctx.fill();
        }

        // Circle fill
        ctx.beginPath();
        ctx.arc(n.x, n.y, n.r, 0, Math.PI * 2);
        if (n.isExact) {
          const grad = ctx.createLinearGradient(n.x - n.r, n.y - n.r, n.x + n.r, n.y + n.r);
          grad.addColorStop(0, "#4F46E5");
          grad.addColorStop(1, "#10B981");
          ctx.fillStyle = grad;
        } else if (n.side === "a") {
          ctx.fillStyle = isDark ? "#6366F1" : "#4F46E5";
        } else {
          ctx.fillStyle = isDark ? "#FB7185" : "#E11D48";
        }
        ctx.fill();
        ctx.lineWidth = 2;
        ctx.strokeStyle = isDark ? "rgba(255,255,255,0.4)" : "#FFFFFF";
        ctx.stroke();

        // Node label pill below
        ctx.font = n.isExact
          ? "700 12px 'Plus Jakarta Sans', sans-serif"
          : "600 11px 'Plus Jakarta Sans', sans-serif";
        ctx.textAlign = "center";
        ctx.textBaseline = "top";
        ctx.fillStyle = isDark ? "#F4F2FF" : "#141322";
        ctx.fillText(n.label, n.x, n.y + n.r + 6);

        if (n.isExact) {
          ctx.font = "800 9px 'Plus Jakarta Sans', sans-serif";
          ctx.fillStyle = "#FFFFFF";
          ctx.textBaseline = "middle";
          ctx.fillText("★", n.x, n.y + 0.5);
        }
        ctx.restore();
      }
    }
  }

  function clamp(v, min, max) {
    return Math.max(min, Math.min(max, v));
  }

  function roundRect(ctx, x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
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

  window.OverlapVisuals = {
    AmbientParticles,
    OverlapConstellation,
  };
})();
