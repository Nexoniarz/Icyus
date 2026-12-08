/* SPDX-License-Identifier: Apache-2.0 */
/* Icyus: the behaviour CSS can't do alone (menus, lists, tabs, dialogs, pickers, toasts).

     ic.setTheme("dark" | "light" | "system")
     ic.openDialog(dialog)
     ic.selectTab(tablist, tab)
     ic.toast(message, options)
     ic.wire(scope)                 after adding content

   Markup, wired on load:
     data-ic-theme="dark"      button that sets the appearance
     data-ic-dialog="id"       button that opens a dialog
     data-ic-tabs              tablist whose [role=tab] children switch their aria-controls panels
     data-ic-close             button that closes its dialog or popover
     data-ic-scroller          frame whose data-ic-scroll buttons move its .ic-scroller
     .ic-reveal, .ic-reveal-group   content that arrives as it scrolls into view
     .ic-card--spotlight       card whose light follows the pointer */

(function (global) {
  "use strict";

  var root = document.documentElement;
  var reducedMotion = global.matchMedia("(prefers-reduced-motion: reduce)");

  function prefersReducedMotion() {
    return reducedMotion.matches;
  }

  /** "light" | "dark" | "system" — system means: follow the environment. */
  function setTheme(theme) {
    if (theme === "system") {
      root.removeAttribute("data-theme");
    } else {
      root.setAttribute("data-theme", theme);
    }
    syncThemeControls(theme);
    root.dispatchEvent(new CustomEvent("ic:theme", { detail: { theme: theme } }));
    return Promise.resolve();
  }

  function syncThemeControls(theme) {
    var controls = document.querySelectorAll("[data-ic-theme]");
    for (var i = 0; i < controls.length; i++) {
      controls[i].setAttribute("aria-pressed", String(controls[i].dataset.icTheme === theme));
    }
  }

  /** Open a <dialog>, given as an element or its id. */
  function openDialog(dialog) {
    if (typeof dialog === "string") dialog = document.getElementById(dialog);
    if (!dialog) return null;
    if (!dialog.open) dialog.showModal();
    return dialog;
  }

  function tabsOf(tablist) {
    return Array.prototype.slice.call(tablist.querySelectorAll('[role="tab"]'));
  }

  /** Select a tab and show its panel. */
  function selectTab(tablist, tab) {
    var tabs = tabsOf(tablist);
    var next = tabs.indexOf(tab);
    var current = -1;

    for (var i = 0; i < tabs.length; i++) {
      if (tabs[i].getAttribute("aria-selected") === "true") current = i;
    }
    if (next < 0 || next === current) return;

    var panelOf = function (candidate) {
      return candidate ? document.getElementById(candidate.getAttribute("aria-controls")) : null;
    };

    tabs.forEach(function (candidate, index) {
      var selected = index === next;
      candidate.setAttribute("aria-selected", String(selected));
      candidate.tabIndex = selected ? 0 : -1;

      var panel = panelOf(candidate);
      if (panel) panel.hidden = !selected;
    });
    tab.focus();
  }

  function initTabs(tablist) {
    tablist.addEventListener("click", function (event) {
      var tab = event.target.closest('[role="tab"]');
      if (tab && tablist.contains(tab)) {
        event.preventDefault();
        selectTab(tablist, tab);
      }
    });

    // The ARIA tabs pattern: arrows move selection, Home and End jump to the
    // ends, and only the selected tab is in the tab order.
    tablist.addEventListener("keydown", function (event) {
      var tabs = tabsOf(tablist);
      var index = tabs.indexOf(document.activeElement);
      if (index < 0) return;

      var vertical = tablist.getAttribute("aria-orientation") === "vertical";
      var back = vertical ? "ArrowUp" : "ArrowLeft";
      var forward = vertical ? "ArrowDown" : "ArrowRight";
      var target = null;

      if (event.key === back) target = tabs[(index - 1 + tabs.length) % tabs.length];
      else if (event.key === forward) target = tabs[(index + 1) % tabs.length];
      else if (event.key === "Home") target = tabs[0];
      else if (event.key === "End") target = tabs[tabs.length - 1];

      if (target) {
        event.preventDefault();
        selectTab(tablist, target);
      }
    });
  }

  /**
   * Wire a scroller's prev/next controls. Scrolling itself is the browser's;
   * this only gives pointers without a horizontal axis somewhere to click, and
   * hides a control once there is nothing left in that direction.
   */
  function initScroller(frame) {
    var track = frame.querySelector(".ic-scroller");
    if (!track) return;

    var controls = frame.querySelectorAll("[data-ic-scroll]");

    function step() {
      var item = track.firstElementChild;
      if (!item) return track.clientWidth * 0.8;
      var gap = parseFloat(getComputedStyle(track).columnGap) || 0;
      return item.getBoundingClientRect().width + gap;
    }

    function update() {
      // A sub-pixel slack, or a fractional scrollWidth leaves a control
      // enabled at an end it cannot move past.
      var offset = Math.abs(track.scrollLeft);
      var atStart = offset <= 1;
      var atEnd = offset >= track.scrollWidth - track.clientWidth - 1;

      controls.forEach(function (control) {
        control.disabled = control.dataset.icScroll === "prev" ? atStart : atEnd;
      });

      // The same two facts decide which edge is allowed to fade.
      frame.toggleAttribute("data-ic-at-start", atStart);
      frame.toggleAttribute("data-ic-at-end", atEnd);
    }

    controls.forEach(function (control) {
      control.addEventListener("click", function () {
        var direction = control.dataset.icScroll === "next" ? 1 : -1;
        if (getComputedStyle(track).direction === "rtl") direction = -direction;
        track.scrollBy({ left: direction * step(), behavior: prefersReducedMotion() ? "auto" : "smooth" });
      });
    });

    track.addEventListener("scroll", update, { passive: true });
    if (typeof ResizeObserver === "function") new ResizeObserver(update).observe(track);
    update();
  }

  /**
   * Reveal content as it scrolls into view. Elements are only marked as
   * waiting here, so a page without this script — or under reduced motion —
   * never hides anything. Each element arrives once and is then left alone.
   */
  var revealer = null;

  function arrive(target) {
    var items = target.classList.contains("ic-reveal-group") ? target.children : [target];
    for (var i = 0; i < items.length; i++) {
      var item = items[i];
      if (prefersReducedMotion()) {
        delete item.dataset.icReveal;
        continue;
      }
      item.style.setProperty("--ic-reveal-index", String(Math.min(i, 12)));
      item.dataset.icReveal = "shown";
      function settle(event) {
        if (event.target !== this || event.animationName !== "ic-arrive") return;
        this.removeEventListener("animationend", settle);
        this.removeEventListener("animationcancel", settle);
        delete this.dataset.icReveal;
        this.style.removeProperty("--ic-reveal-index");
      }
      item.addEventListener("animationend", settle);
      item.addEventListener("animationcancel", settle);
    }
  }

  function initReveal(scope) {
    if (prefersReducedMotion() || typeof global.IntersectionObserver !== "function") return;

    revealer = revealer || new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        revealer.unobserve(entry.target);
        arrive(entry.target);
      });
    }, { rootMargin: "0px 0px -8% 0px" });

    scope.querySelectorAll(".ic-reveal, .ic-reveal-group").forEach(function (target) {
      if (target.dataset.icRevealWired) return;
      target.dataset.icRevealWired = "";
      var items = target.classList.contains("ic-reveal-group") ? target.children : [target];
      for (var i = 0; i < items.length; i++) items[i].dataset.icReveal = "pending";
      revealer.observe(target);
    });
  }

  /**
   * The light on a .ic-card--spotlight sits under the pointer. One listener
   * for the whole document, so cards added later need no wiring.
   */
  function trackSpotlight(event) {
    if (event.pointerType && event.pointerType !== "mouse") return;
    var surface = event.target.closest && event.target.closest(".ic-card--spotlight");
    if (!surface || prefersReducedMotion() || surface.closest('[data-effects="reduced"]')) return;
    var box = surface.getBoundingClientRect();
    surface.style.setProperty("--ic-pointer-x", event.clientX - box.left + "px");
    surface.style.setProperty("--ic-pointer-y", event.clientY - box.top + "px");
  }

  /**
   * A .ic-slider keeps its fill in step with its value, and, with data-ic-var,
   * writes that value into a CSS custom property: on :root by default, or on
   * the element data-ic-var-target selects. The property is the source of
   * truth, so the slider starts where the stylesheet already is.
   */
  function initSlider(slider) {
    if (slider.dataset.icSliderWired) return;
    slider.dataset.icSliderWired = "";

    var name = slider.dataset.icVar;
    var target = document.documentElement;
    if (name && slider.dataset.icVarTarget) {
      target = document.querySelector(slider.dataset.icVarTarget) || target;
    }

    function fill() {
      var min = parseFloat(slider.min || "0");
      var max = parseFloat(slider.max || "100");
      var fraction = max > min ? (parseFloat(slider.value) - min) / (max - min) : 0;
      // The fill ends under the middle of the thumb, which travels one thumb
      // width less than the track.
      slider.style.setProperty(
        "--ic-slider-pos",
        "calc(" + (fraction * 100).toFixed(2) + "% + " + (0.5 - fraction).toFixed(3) + " * var(--_thumb))"
      );
    }

    if (name) {
      var current = parseFloat(getComputedStyle(target).getPropertyValue(name));
      if (!isNaN(current)) slider.value = current;
    }
    fill();

    slider.addEventListener("input", function () {
      fill();
      if (name) target.style.setProperty(name, slider.value);
    });
  }

  /* ------------------------------------------------------------------------
     Calendar
     ------------------------------------------------------------------------ */

  function pad(n) {
    return (n < 10 ? "0" : "") + n;
  }

  function isoDate(date) {
    return date.getFullYear() + "-" + pad(date.getMonth() + 1) + "-" + pad(date.getDate());
  }

  function parseDate(text) {
    var match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(text || "");
    return match ? new Date(+match[1], +match[2] - 1, +match[3]) : null;
  }

  function weekStart(locale) {
    try {
      var info = new Intl.Locale(locale || navigator.language);
      var week = info.getWeekInfo ? info.getWeekInfo() : info.weekInfo;
      if (week && week.firstDay) return week.firstDay % 7;
    } catch (error) { /* fall through to Monday */ }
    return 1;
  }

  /**
   * Builds and drives one .ic-calendar. Configuration is data-*: ic-value
   * (YYYY-MM-DD), ic-min, ic-max, ic-locale, ic-week-start (0 = Sunday).
   * Choosing a day sets data-ic-value and fires `ic:date` with
   * { value, date }. 
   */
  function initCalendar(calendar) {
    if (calendar.dataset.icCalendarWired) return;
    calendar.dataset.icCalendarWired = "";

    var locale = calendar.dataset.icLocale || document.documentElement.lang || undefined;
    var now = new Date();
    var today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
    var selected = parseDate(calendar.dataset.icValue);
    var min = parseDate(calendar.dataset.icMin);
    var max = parseDate(calendar.dataset.icMax);
    var first = calendar.dataset.icWeekStart !== undefined
      ? parseInt(calendar.dataset.icWeekStart, 10) % 7
      : weekStart(locale);
    var active = selected || today;
    var view = new Date(active.getFullYear(), active.getMonth(), 1);

    var title = calendar.querySelector(".ic-calendar__title");
    var grid = calendar.querySelector(".ic-calendar__grid");
    if (!grid) {
      grid = document.createElement("div");
      grid.className = "ic-calendar__grid";
      grid.setAttribute("role", "grid");
      calendar.appendChild(grid);
    }
    if (title) {
      if (!title.id) title.id = "ic-calendar-" + Math.random().toString(36).slice(2, 8);
      grid.setAttribute("aria-labelledby", title.id);
    }

    var pop = false;

    function render() {
      if (title) title.textContent = view.toLocaleDateString(locale, { month: "long", year: "numeric" });
      grid.textContent = "";

      var head = document.createElement("div");
      head.setAttribute("role", "row");
      for (var d = 0; d < 7; d++) {
        var name = document.createElement("span");
        name.className = "ic-calendar__weekday";
        name.setAttribute("role", "columnheader");
        // 2023-01-01 was a Sunday.
        name.textContent = new Date(2023, 0, 1 + ((first + d) % 7))
          .toLocaleDateString(locale, { weekday: "short" });
        head.appendChild(name);
      }
      grid.appendChild(head);

      var offset = (view.getDay() - first + 7) % 7;
      var cursor = new Date(view.getFullYear(), view.getMonth(), 1 - offset);
      var activeIso = isoDate(active);
      var selectedIso = selected ? isoDate(selected) : "";
      var todayIso = isoDate(today);
      var row;

      // Six weeks every month, so the calendar never changes height.
      for (var i = 0; i < 42; i++) {
        if (i % 7 === 0) {
          row = document.createElement("div");
          row.setAttribute("role", "row");
          grid.appendChild(row);
        }
        var iso = isoDate(cursor);
        var day = document.createElement("button");
        if (pop && iso === selectedIso) day.dataset.icPop = "";
        day.type = "button";
        day.className = "ic-calendar__day";
        day.setAttribute("role", "gridcell");
        day.dataset.date = iso;
        day.textContent = cursor.getDate();
        day.setAttribute("aria-label", cursor.toLocaleDateString(locale, { dateStyle: "full" }));
        if (cursor.getMonth() !== view.getMonth()) day.dataset.outside = "";
        if (iso === todayIso) day.setAttribute("aria-current", "date");
        if (iso === selectedIso) day.setAttribute("aria-selected", "true");
        if ((min && cursor < min) || (max && cursor > max)) day.disabled = true;
        day.tabIndex = iso === activeIso && !day.disabled ? 0 : -1;
        row.appendChild(day);
        cursor.setDate(cursor.getDate() + 1);
      }

      // The active day may sit outside this month's grid after a step.
      if (!grid.querySelector('[tabindex="0"]')) {
        var anchor = grid.querySelector(".ic-calendar__day:not([data-outside]):not(:disabled)");
        if (anchor) anchor.tabIndex = 0;
      }
    }

    function focusActive() {
      var button = grid.querySelector('[data-date="' + isoDate(active) + '"]');
      if (button) button.focus();
    }

    function show(date, focus) {
      active = date;
      view = new Date(date.getFullYear(), date.getMonth(), 1);
      render();
      pop = false;
      if (focus) focusActive();
    }

    // Same day in another month, or its last day: 31 January + 1 is 28 February, not 3 March.
    function addMonths(date, count) {
      var target = new Date(date.getFullYear(), date.getMonth() + count, 1);
      var last = new Date(target.getFullYear(), target.getMonth() + 1, 0).getDate();
      target.setDate(Math.min(date.getDate(), last));
      return target;
    }

    function stepMonth(count) {
      var from = new Date(view.getFullYear(), view.getMonth(), 1);
      var target = addMonths(from, count);
      var last = new Date(target.getFullYear(), target.getMonth() + 1, 0).getDate();
      target.setDate(Math.min(active.getDate(), last));
      show(target, false);
    }

    function choose(button) {
      selected = parseDate(button.dataset.date);
      active = selected;
      pop = true;
      calendar.dataset.icValue = button.dataset.date;
      if (button.dataset.outside !== undefined) {
        show(selected, true);
      } else {
        grid.querySelectorAll('[aria-selected="true"]').forEach(function (other) {
          other.removeAttribute("aria-selected");
          delete other.dataset.icPop;
        });
        button.setAttribute("aria-selected", "true");
        button.dataset.icPop = "";
        pop = false;
      }
      calendar.dispatchEvent(new CustomEvent("ic:date", {
        bubbles: true,
        detail: { value: button.dataset.date, date: selected },
      }));
    }

    calendar.addEventListener("click", function (event) {
      var step = event.target.closest("[data-ic-calendar-step]");
      if (step && calendar.contains(step)) {
        stepMonth(parseInt(step.dataset.icCalendarStep, 10));
        return;
      }
      var day = event.target.closest(".ic-calendar__day");
      if (day && !day.disabled) choose(day);
    });

    grid.addEventListener("keydown", function (event) {
      var day = event.target.closest(".ic-calendar__day");
      if (!day) return;
      var rtl = getComputedStyle(calendar).direction === "rtl";
      var from = parseDate(day.dataset.date);
      var to = new Date(from.getFullYear(), from.getMonth(), from.getDate());
      switch (event.key) {
        case "ArrowLeft": to.setDate(to.getDate() + (rtl ? 1 : -1)); break;
        case "ArrowRight": to.setDate(to.getDate() + (rtl ? -1 : 1)); break;
        case "ArrowUp": to.setDate(to.getDate() - 7); break;
        case "ArrowDown": to.setDate(to.getDate() + 7); break;
        case "Home": to.setDate(to.getDate() - ((to.getDay() - first + 7) % 7)); break;
        case "End": to.setDate(to.getDate() + 6 - ((to.getDay() - first + 7) % 7)); break;
        case "PageUp": to = addMonths(from, event.shiftKey ? -12 : -1); break;
        case "PageDown": to = addMonths(from, event.shiftKey ? 12 : 1); break;
        default: return;
      }
      event.preventDefault();
      if (min && to < min) to = new Date(min);
      if (max && to > max) to = new Date(max);
      show(to, true);
    });

    render();
  }

  /* ------------------------------------------------------------------------
     Time picker
     ------------------------------------------------------------------------ */

  /**
   * Builds and drives one .ic-timepicker from data-*: ic-value (HH:MM, 24h),
   * ic-hours ("24", the default, or "12" for an AM/PM wheel), ic-step (minute
   * interval), ic-name (adds a hidden input for forms) and ic-format-toggle
   * (adds a third wheel of 24H / AM / PM: swiping it changes the format). The
   * value is always 24-hour,
   * whatever the wheels show. Fires `ic:time` with { value } as the wheels
   * settle on a new row.
   */
  function initTimePicker(picker) {
    if (picker.dataset.icTimeWired) return;
    picker.dataset.icTimeWired = "";

    var twelve = picker.dataset.icHours === "12";
    var step = Math.max(1, parseInt(picker.dataset.icStep || "1", 10));
    var now = new Date();
    var match = /^(\d{1,2}):(\d{2})$/.exec(picker.dataset.icValue || "");
    var h24 = match ? parseInt(match[1], 10) % 24 : now.getHours();
    var minute = match ? parseInt(match[2], 10) % 60 : now.getMinutes();

    var minuteItems = [];
    for (var m = 0; m < 60; m += step) minuteItems.push(pad(m));

    var wheels = document.createElement("div");
    wheels.className = "ic-timepicker__wheels";
    var hourColumn, minuteColumn, periodColumn, formatColumn;
    var field = null;
    var modeTimer = 0;
    var withFormat = picker.hasAttribute("data-ic-format-toggle");
    var placed = false;
    var last = "";

    function indexOf(column) {
      var row = column.firstElementChild ? column.firstElementChild.offsetHeight : 0;
      if (!row) return -1;
      return Math.max(0, Math.min(column.children.length - 1, Math.round(column.scrollTop / row)));
    }

    function scrollTo(column, index, smooth) {
      var row = column.firstElementChild.offsetHeight;
      column.scrollTo({ top: index * row, behavior: smooth && !prefersReducedMotion() ? "smooth" : "auto" });
    }

    function mark(column, index) {
      for (var i = 0; i < column.children.length; i++) {
        column.children[i].setAttribute("aria-selected", i === index ? "true" : "false");
      }
    }

    function read() {
      var hi = indexOf(hourColumn);
      var mi = indexOf(minuteColumn);
      if (hi < 0 || mi < 0) return;
      var fi = formatColumn ? indexOf(formatColumn) : -1;
      if (formatColumn && fi < 0) return;

      // The format wheel disagrees with the hour wheel: a new format was
      // swiped to. Wait for it to settle, then rebuild the hours for it.
      if (formatColumn && (fi > 0) !== twelve) {
        global.clearTimeout(modeTimer);
        modeTimer = global.setTimeout(switchFormat, 120);
        return;
      }

      var pm = formatColumn ? fi === 2 : periodColumn ? indexOf(periodColumn) === 1 : false;
      mark(hourColumn, hi);
      mark(minuteColumn, mi);
      if (formatColumn) mark(formatColumn, fi);
      else if (periodColumn) mark(periodColumn, pm ? 1 : 0);

      var hour = twelve ? ((hi + 1) % 12) + (pm ? 12 : 0) : hi;
      var value = pad(hour) + ":" + minuteItems[mi];
      if (value === last) return;
      last = value;
      // place() replays these when the picker is shown again, so they must
      // follow the wheels rather than stay at what it was built with.
      h24 = hour;
      minute = parseInt(minuteItems[mi], 10);
      picker.dataset.icValue = value;
      if (field) field.value = value;
      picker.dispatchEvent(new CustomEvent("ic:time", { bubbles: true, detail: { value: value } }));
    }

    // Puts the wheels where the value says. Needs layout, so it runs when the
    // picker becomes visible, not when it is built (it may sit in a closed
    // popover).
    function place() {
      if (!hourColumn.firstElementChild || !hourColumn.firstElementChild.offsetHeight) return;
      placed = true;
      var hi = twelve ? ((h24 % 12) || 12) - 1 : h24;
      var mi = Math.round(minute / step) % minuteItems.length;
      scrollTo(hourColumn, hi, false);
      scrollTo(minuteColumn, mi, false);
      if (formatColumn) scrollTo(formatColumn, twelve ? (h24 >= 12 ? 2 : 1) : 0, false);
      else if (periodColumn) scrollTo(periodColumn, h24 >= 12 ? 1 : 0, false);
      read();
    }

    // Going to 12-hour takes the half of the day that was swiped to; going back
    // to 24-hour keeps the moment, which the hour wheel has been tracking.
    function switchFormat() {
      var fi = indexOf(formatColumn);
      if (fi < 0) return;
      var wants = fi > 0;
      if (wants === twelve) { read(); return; }
      if (wants) h24 = (h24 % 12) + (fi === 2 ? 12 : 0);
      twelve = wants;
      picker.dataset.icHours = twelve ? "12" : "24";
      build();
    }

    function buildColumn(label, items) {
      var list = document.createElement("ul");
      list.className = "ic-timepicker__column";
      list.setAttribute("role", "listbox");
      list.setAttribute("aria-label", label);
      list.tabIndex = 0;
      items.forEach(function (text) {
        var option = document.createElement("li");
        option.className = "ic-timepicker__option";
        option.setAttribute("role", "option");
        option.textContent = text;
        list.appendChild(option);
      });

      // Past either end the wheel gives, as a phone's list does, then springs
      // back — for a wheel or trackpad here, and for a finger or mouse drag
      // below. The distance has resistance: the further it is pulled, the less
      // each notch moves it.
      var pull = 0;
      var settle = 0;
      // A phone's list gives a fraction of a row, not a whole one: any more and
      // the row under the lens looks like its neighbour.
      function limitOf() {
        var first = list.firstElementChild;
        return Math.max(8, Math.round((first ? first.offsetHeight : 36) * 0.4));
      }
      var colFrame = 0;

      function clearPull() {
        pull = 0;
        delete list.dataset.icPulling;
        list.style.removeProperty("--ic-pull");
      }

      // `hold` keeps the pull until clearPull() — a finger or button is still
      // down — instead of releasing it after the wheel goes quiet.
      function setPull(value, hold) {
        pull = value;
        list.style.setProperty("--ic-pull", value.toFixed(1) + "px");
        list.dataset.icPulling = "";
        global.clearTimeout(settle);
        if (!hold) settle = global.setTimeout(clearPull, 90);
      }

      // Dragging, for every kind of pointer. A mouse has no native drag-scroll,
      // and touch is taken over too (touch-action: none on the wheel) so that a
      // phone, a desktop browser's phone mode and a mouse all run the same code:
      // the same inertia, the same give at the ends, nothing left to each
      // engine's own panning. Snapping is off while the pointer is down so the
      // list follows it, and on release the list coasts to the row the motion
      // was heading for.
      var drag = null;

      list.addEventListener("pointerdown", function (event) {
        if (event.button !== 0) return;
        drag = {
          id: event.pointerId, y: event.clientY, top: list.scrollTop,
          lastY: event.clientY, lastT: event.timeStamp, velocity: 0, moved: false,
        };
      });

      list.addEventListener("pointermove", function (event) {
        if (!drag || event.pointerId !== drag.id) return;
        var dy = event.clientY - drag.y;
        if (!drag.moved) {
          if (Math.abs(dy) < 4) return;
          // Only now is it a drag and not a click, so only now is the pointer
          // captured; capturing earlier would redirect the click to the list.
          drag.moved = true;
          list.setPointerCapture(event.pointerId);
          list.style.scrollSnapType = "none";
          list.dataset.icDragging = "";
        }
        var elapsed = event.timeStamp - drag.lastT;
        if (elapsed > 0) drag.velocity = (event.clientY - drag.lastY) / elapsed;
        drag.lastY = event.clientY;
        drag.lastT = event.timeStamp;

        var max = list.scrollHeight - list.clientHeight;
        var target = drag.top - dy;
        if (target < 0 || target > max) {
          list.scrollTop = target < 0 ? 0 : max;
          var over = target < 0 ? -target : target - max;
          if (!prefersReducedMotion()) {
            setPull((target < 0 ? 1 : -1) * Math.min(limitOf(), over * 0.35), true);
          }
        } else {
          list.scrollTop = target;
          if (pull) clearPull();
        }
      });

      function endDrag(event) {
        if (!drag || event.pointerId !== drag.id) return;
        var moved = drag.moved;
        var velocity = drag.velocity;
        drag = null;
        if (!moved) return;
        delete list.dataset.icDragging;
        list.style.scrollSnapType = "";
        clearPull();
        // Coast: carry the release speed a little way on, then settle on a row.
        var row = list.firstElementChild.offsetHeight;
        var ahead = list.scrollTop - velocity * 160;
        var index = Math.max(0, Math.min(list.children.length - 1, Math.round(ahead / row)));
        scrollTo(list, index, true);
      }

      list.addEventListener("pointerup", endDrag);
      list.addEventListener("pointercancel", endDrag);

      list.addEventListener("wheel", function (event) {
        if (prefersReducedMotion()) return;
        var atTop = list.scrollTop <= 0;
        var atBottom = list.scrollTop >= list.scrollHeight - list.clientHeight - 1;
        // Chromium reports a wheel notch in pixels (~100); Firefox reports it
        // in lines (~3). Both are brought to pixels, or the pull would be
        // invisible in one of them.
        var delta = event.deltaY * (event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? list.clientHeight : 1);
        var pushing = (atTop && delta < 0) || (atBottom && delta > 0);
        if (!pushing && !pull) return;
        if (drag && drag.moved) return;
        event.preventDefault();
        var limit = limitOf();
        var next = pull - delta * 0.12 * (1 - Math.abs(pull) / limit);
        setPull(Math.max(-limit, Math.min(limit, next)));
      }, { passive: false });

      // A key pressed at the end nudges the wheel instead of doing nothing.
      list.icNudge = function (direction) {
        if (!prefersReducedMotion()) setPull(direction * Math.round(limitOf() * 0.4));
      };

      // The format changes the moment the format wheel comes to rest, not a
      // fixed wait after it stops being touched.
      list.addEventListener("scrollend", function () {
        if (list !== formatColumn) return;
        global.clearTimeout(modeTimer);
        switchFormat();
      });

      // One frame slot per wheel: with a slot shared across the picker, a scroll
      // on one wheel could swallow the last scroll event of another and leave
      // its rows and its value one step behind.
      list.addEventListener("scroll", function () {
        if (colFrame) return;
        colFrame = global.requestAnimationFrame(function () { colFrame = 0; read(); drum(list); });
      }, { passive: true });

      list.addEventListener("click", function (event) {
        var option = event.target.closest(".ic-timepicker__option");
        if (option) scrollTo(list, Array.prototype.indexOf.call(list.children, option), true);
      });

      list.addEventListener("keydown", function (event) {
        var index = indexOf(list);
        var end = list.children.length - 1;
        var to;
        switch (event.key) {
          case "ArrowUp": to = index - 1; break;
          case "ArrowDown": to = index + 1; break;
          case "PageUp": to = index - 5; break;
          case "PageDown": to = index + 5; break;
          case "Home": to = 0; break;
          case "End": to = end; break;
          default: return;
        }
        event.preventDefault();
        var clamped = Math.max(0, Math.min(end, to));
        if (clamped === index) list.icNudge(to < index ? 1 : -1);
        scrollTo(list, clamped, true);
      });
      return list;
    }

    // The drum effect is a CSS scroll-driven animation (see timepicker.css).
    // Where that does not exist — Firefox — the same curve is applied from the
    // scroll position here, so the wheels look the same in both. Only the few
    // rows near the lens are touched.
    var scrollDriven = global.CSS && global.CSS.supports && global.CSS.supports("animation-timeline", "view()");

    function drum(list) {
      if (scrollDriven || prefersReducedMotion()) return;
      var first = list.firstElementChild;
      var row = first ? first.offsetHeight : 0;
      if (!row) return;
      var centre = list.scrollTop / row;
      var reach = list.clientHeight + row;
      for (var i = 0; i < list.children.length; i++) {
        var away = i - centre;
        var option = list.children[i];
        if (Math.abs(away) > 3) {
          option.style.opacity = "0.25";
          continue;
        }
        // 1 at the lens, 0 at the edge of the wheel; the CSS keyframes, spelt out.
        var near = 1 - Math.min(1, Math.abs(away) * row / reach * 2);
        option.style.scale = String(0.78 + 0.22 * near);
        option.style.opacity = String(0.25 + 0.75 * near);
        option.style.rotate = "x " + ((away < 0 ? 1 : -1) * 52 * (1 - near)).toFixed(1) + "deg";
      }
    }

    function colon() {
      var mark = document.createElement("span");
      mark.className = "ic-timepicker__separator";
      mark.setAttribute("aria-hidden", "true");
      mark.textContent = ":";
      return mark;
    }

    // The wheels depend on the format, so a change of format rebuilds them and
    // lands on the same moment in the new layout.
    function build() {
      var hourItems = [];
      var count = twelve ? 12 : 24;
      for (var h = 0; h < count; h++) hourItems.push(twelve ? String(h + 1) : pad(h));

      var refocus = formatColumn && formatColumn === document.activeElement;
      wheels.textContent = "";
      hourColumn = buildColumn("Hours", hourItems);
      minuteColumn = buildColumn("Minutes", minuteItems);
      formatColumn = withFormat ? buildColumn("Time format", ["24H", "AM", "PM"]) : null;
      periodColumn = twelve && !withFormat ? buildColumn("AM or PM", ["AM", "PM"]) : null;
      wheels.appendChild(hourColumn);
      wheels.appendChild(colon());
      wheels.appendChild(minuteColumn);
      if (formatColumn) wheels.appendChild(formatColumn);
      else if (periodColumn) wheels.appendChild(periodColumn);

      placed = false;
      place();
      [hourColumn, minuteColumn, formatColumn || periodColumn].forEach(function (list) {
        if (list) drum(list);
      });

      if (refocus && formatColumn) formatColumn.focus({ preventScroll: true });
    }

    picker.textContent = "";
    picker.setAttribute("role", "group");
    if (!picker.hasAttribute("aria-label") && !picker.hasAttribute("aria-labelledby")) {
      picker.setAttribute("aria-label", "Time");
    }
    picker.appendChild(wheels);

    if (picker.dataset.icName) {
      field = document.createElement("input");
      field.type = "hidden";
      field.name = picker.dataset.icName;
      picker.appendChild(field);
    }

    build();

    if (typeof global.IntersectionObserver === "function") {
      // A hidden element loses its scroll offsets, so the wheels are put back
      // each time the picker reappears — and only then, never while it is on
      // screen and being turned.
      var seen = new global.IntersectionObserver(function (entries) {
        var visible = entries.some(function (entry) { return entry.isIntersecting; });
        if (!visible) placed = false;
        else if (!placed) place();
      });
      seen.observe(picker);
    }
  }

  /* ------------------------------------------------------------------------
     Popup list
     ------------------------------------------------------------------------ */

  /**
   * Gives a .ic-menu--listbox the behaviour of a native select: arrows,
   * Home/End, type-ahead, Enter/Space to choose, and filtering when it holds a
   * .ic-menu__search. The trigger is the element whose popovertarget is the
   * list's id; it receives `ic:select` with { value, label } and keeps the
   * choice in data-ic-value.
   */
  function initListbox(list) {
    if (list.dataset.icListWired || !list.id) return;
    list.dataset.icListWired = "";

    var trigger = document.querySelector('[popovertarget="' + list.id + '"]');
    var label = trigger && (trigger.querySelector("[data-ic-picker-label]") || trigger);
    var search = list.querySelector(".ic-menu__search");
    var buffer = "";
    var bufferTimer = 0;

    function options() {
      return Array.prototype.filter.call(list.querySelectorAll('[role="option"]'), function (option) {
        return !option.hidden && !option.disabled && option.getAttribute("aria-disabled") !== "true";
      });
    }

    function choose(option) {
      list.querySelectorAll('[role="option"]').forEach(function (other) {
        other.setAttribute("aria-selected", other === option ? "true" : "false");
      });
      var text = option.dataset.label || option.textContent.trim();
      var value = option.dataset.value !== undefined ? option.dataset.value : text;
      if (trigger) {
        if (label) label.textContent = text;
        trigger.removeAttribute("data-empty");
        trigger.dataset.icValue = value;
        trigger.dispatchEvent(new CustomEvent("ic:select", {
          bubbles: true,
          detail: { value: value, label: text },
        }));
      }
      list.hidePopover();
      if (trigger) trigger.focus();
    }

    function focusAt(items, index) {
      if (!items.length) return;
      items[(index + items.length) % items.length].focus();
    }

    function filter() {
      var query = search.value.trim().toLowerCase();
      list.querySelectorAll('[role="option"]').forEach(function (option) {
        option.hidden = query !== "" && option.textContent.toLowerCase().indexOf(query) === -1;
      });
    }

    list.setAttribute("role", "listbox");
    if (trigger) {
      trigger.setAttribute("aria-haspopup", "listbox");
      trigger.setAttribute("aria-expanded", "false");
      trigger.addEventListener("keydown", function (event) {
        if (event.key === "ArrowDown" || event.key === "ArrowUp") {
          event.preventDefault();
          list.showPopover();
        }
      });
    }

    list.addEventListener("toggle", function (event) {
      var open = event.newState === "open";
      if (trigger) trigger.setAttribute("aria-expanded", open ? "true" : "false");
      if (!open) return;
      if (search) {
        search.value = "";
        filter();
        search.focus();
      } else {
        var items = options();
        var current = list.querySelector('[aria-selected="true"]');
        (current && !current.hidden ? current : items[0] || list).focus();
      }
    });

    list.addEventListener("click", function (event) {
      var option = event.target.closest('[role="option"]');
      if (option && list.contains(option) && !option.disabled) choose(option);
    });

    if (search) search.addEventListener("input", filter);

    list.addEventListener("keydown", function (event) {
      var items = options();
      var index = items.indexOf(document.activeElement);
      var typing = event.target === search;

      switch (event.key) {
        case "ArrowDown":
          event.preventDefault();
          focusAt(items, typing ? 0 : index + 1);
          return;
        case "ArrowUp":
          event.preventDefault();
          if (typing) return;
          if (index === 0 && search) search.focus();
          else focusAt(items, index - 1);
          return;
        case "Home":
          if (typing) return;
          event.preventDefault();
          focusAt(items, 0);
          return;
        case "End":
          if (typing) return;
          event.preventDefault();
          focusAt(items, items.length - 1);
          return;
        case "Enter":
          if (typing && items.length) {
            event.preventDefault();
            choose(items[0]);
          }
          return;
      }

      // Type-ahead, for a list with nothing to type into.
      if (typing || event.ctrlKey || event.metaKey || event.altKey || event.key.length !== 1) return;
      buffer += event.key.toLowerCase();
      global.clearTimeout(bufferTimer);
      bufferTimer = global.setTimeout(function () { buffer = ""; }, 600);
      var hit = items.filter(function (option) {
        return option.textContent.trim().toLowerCase().indexOf(buffer) === 0;
      })[0];
      if (hit) hit.focus();
    });
  }

  /** A plain menu: arrows, Home and End move between its rows. */
  function initMenu(menu) {
    function items() {
      return Array.prototype.filter.call(menu.querySelectorAll(".ic-menu__item"), function (item) {
        return !item.hidden && !item.disabled && item.getAttribute("aria-disabled") !== "true";
      });
    }

    menu.addEventListener("toggle", function (event) {
      var first = event.newState === "open" && items()[0];
      if (first) first.focus();
    });

    menu.addEventListener("keydown", function (event) {
      var list = items();
      var index = list.indexOf(document.activeElement);
      var to;
      if (event.key === "ArrowDown") to = index + 1;
      else if (event.key === "ArrowUp") to = index < 0 ? -1 : index - 1;
      else if (event.key === "Home") to = 0;
      else if (event.key === "End") to = -1;
      else return;
      if (!list.length || /^(INPUT|TEXTAREA|SELECT)$/.test(event.target.tagName)) return;
      event.preventDefault();
      list[(to + list.length) % list.length].focus();
    });
  }

  /* ------------------------------------------------------------------------
     Toast
     ------------------------------------------------------------------------ */

  var toasts = null;

  /**
   * A short message at the bottom of the screen that goes away by itself.
   *   ic.toast("Saved");
   *   ic.toast("File deleted", { action: "Undo", onAction: restore });
   * Options: action, onAction, duration (ms; 0 stays until closed), tone
   * ("error"). It waits while the pointer or the focus is on it. Returns a
   * function that closes it.
   */
  function toast(message, options) {
    options = options || {};
    // inside an open modal dialog if there is one: everything outside it is inert
    var open = document.querySelectorAll("dialog:modal");
    var host = open.length ? open[open.length - 1] : document.body;
    if (!toasts || toasts.parentNode !== host) {
      toasts = host.querySelector(":scope > .ic-toasts");
      if (!toasts) {
        toasts = document.createElement("div");
        toasts.className = "ic-toasts";
        toasts.setAttribute("role", "status");
        host.appendChild(toasts);
      }
    }
    var region = toasts;

    var item = document.createElement("div");
    item.className = "ic-toast" + (options.tone === "error" ? " ic-toast--error" : "");
    var text = document.createElement("span");
    text.textContent = message;
    item.appendChild(text);

    var timer = 0;
    var closed = false;
    var duration = options.duration !== undefined ? options.duration : options.action ? 8000 : 4000;

    function close() {
      if (closed) return;
      closed = true;
      global.clearTimeout(timer);
      item.dataset.leaving = "";
      global.setTimeout(function () { item.remove(); }, prefersReducedMotion() ? 0 : 200);
    }

    function wait() { global.clearTimeout(timer); }

    function run() {
      wait();
      if (duration && !closed) timer = global.setTimeout(close, duration);
    }

    function button(label, className, act) {
      var control = document.createElement("button");
      control.type = "button";
      control.className = className;
      control.textContent = label;
      control.addEventListener("click", function () {
        if (act) act();
        close();
      });
      item.appendChild(control);
      return control;
    }

    if (options.action) button(options.action, "ic-toast__action", options.onAction);
    if (!duration) button("\u00d7", "ic-toast__close").setAttribute("aria-label", "Close");

    item.addEventListener("pointerenter", wait);
    item.addEventListener("pointerleave", run);
    item.addEventListener("focusin", wait);
    item.addEventListener("focusout", run);

    // a live region only announces what arrives after it exists
    global.setTimeout(function () {
      region.appendChild(item);
      while (region.children.length > 3) region.firstElementChild.remove();
      run();
    }, 30);
    return close;
  }

  /**
   * A checkbox with data-ic-tristate cycles unchecked → checked → partial →
   * unchecked. The browser only offers the first two by clicking, and the third
   * only from script, so a partial state could be shown but never chosen.
   * data-ic-tristate="partial" starts it partial.
   */
  function initTristate(box) {
    if (box.dataset.icTristateWired) return;
    box.dataset.icTristateWired = "";
    var states = ["off", "on", "partial"];
    var state = box.dataset.icTristate === "partial" ? 2 : box.checked ? 1 : 0;

    function apply() {
      box.checked = state === 1;
      box.indeterminate = state === 2;
      box.dataset.icState = states[state];
    }

    box.addEventListener("click", function () {
      state = (state + 1) % 3;
      apply();
    });
    apply();
  }

  function dismissTooltips(event) {
    if (event.key !== "Escape") return;
    document.querySelectorAll(".ic-tooltip:focus-within, .ic-tooltip:hover").forEach(function (tooltip) {
      tooltip.setAttribute("data-ic-tooltip-dismissed", "");
    });
  }

  function rearmTooltip(event) {
    var tooltip = event.target.closest && event.target.closest(".ic-tooltip[data-ic-tooltip-dismissed]");
    if (!tooltip || tooltip.contains(event.relatedTarget)) return;

    // Reopen on the next interaction once both focus and pointer have left.
    if (event.type === "focusout" ? !tooltip.matches(":hover") : !tooltip.matches(":focus-within")) {
      tooltip.removeAttribute("data-ic-tooltip-dismissed");
    }
  }

  // wire() may be called again after content is added: each element is bound once.
  var bound = new WeakMap();

  function each(scope, selector, key, action) {
    scope.querySelectorAll(selector).forEach(function (element) {
      var keys = bound.get(element) || {};
      if (keys[key]) return;
      keys[key] = true;
      bound.set(element, keys);
      action(element);
    });
  }

  function wire(scope) {
    scope = scope || document;

    each(scope, "[data-ic-theme]", "theme", function (control) {
      control.addEventListener("click", function () {
        setTheme(control.dataset.icTheme);
      });
    });

    each(scope, "[data-ic-dialog]", "dialog", function (trigger) {
      trigger.addEventListener("click", function () {
        openDialog(trigger.dataset.icDialog);
      });
    });

    each(scope, "[data-ic-tabs]", "tabs", initTabs);
    each(scope, "[data-ic-scroller]", "scroller", initScroller);
    scope.querySelectorAll(".ic-slider").forEach(initSlider);
    scope.querySelectorAll("input[data-ic-tristate]").forEach(initTristate);
    scope.querySelectorAll("[data-ic-calendar]").forEach(initCalendar);
    scope.querySelectorAll("[data-ic-timepicker]").forEach(initTimePicker);
    scope.querySelectorAll(".ic-menu--listbox").forEach(initListbox);
    each(scope, ".ic-menu:not(.ic-menu--listbox)", "menu", initMenu);
    initReveal(scope);

    each(scope, "[data-ic-close]", "close", function (control) {
      control.addEventListener("click", function () {
        var owner = control.closest("dialog, [popover]");
        if (!owner) return;
        if (owner.tagName === "DIALOG") owner.close();
        else owner.hidePopover();
      });
    });

    // A dialog closes when the scrim is clicked, but not when a drag merely
    // ends there.
    each(scope, "dialog.ic-dialog", "scrim", function (dialog) {
      dialog.addEventListener("mousedown", function (event) {
        if (event.target === dialog) dialog.close();
      });
    });
  }

  global.ic = {
    setTheme: setTheme,
    syncThemeControls: syncThemeControls,
    openDialog: openDialog,
    selectTab: selectTab,
    toast: toast,
    initScroller: initScroller,
    initSlider: initSlider,
    initCalendar: initCalendar,
    initTimePicker: initTimePicker,
    initListbox: initListbox,
    wire: wire,
    prefersReducedMotion: prefersReducedMotion,
  };

  document.addEventListener("pointermove", trackSpotlight, { passive: true });
  document.addEventListener("keydown", dismissTooltips);
  document.addEventListener("focusout", rearmTooltip);
  document.addEventListener("pointerout", rearmTooltip);

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", function () { wire(); });
  } else {
    wire();
  }
})(window);
