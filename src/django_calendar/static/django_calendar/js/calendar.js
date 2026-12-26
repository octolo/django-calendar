(function (global) {
  async function mount(options) {
    const element = document.querySelector(options.element);
    if (!element) {
      throw new Error("Calendar element not found");
    }
    const response = await fetch(options.configUrl, { credentials: "same-origin" });
    if (!response.ok) {
      throw new Error("Unable to load calendar config");
    }
    const config = await response.json();
    element.setAttribute("locale", config.locale || "fr-FR");
    element.setAttribute("view", config.view || "month");
    element.setAttribute("time-zone", config.timeZone || "UTC");
    element.setAttribute("week-starts-on", String(config.weekStartsOn ?? 1));
    element.config = {
      locale: config.locale,
      timeZone: config.timeZone,
      weekStartsOn: config.weekStartsOn,
      view: config.view,
      sources: config.sources || [],
    };
  }

  global.DjangoCalendar = { mount };
})(window);
