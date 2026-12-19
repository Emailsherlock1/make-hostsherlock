function parseResults(results) {
  if (!Array.isArray(results)) return results;
  return results.map((item) => {
    if (!item || !item.checked_at) return item;
    return { ...item, checked_at: iml.parseDate(item.checked_at, 'YYYY-MM-DDTHH:mm:ssZ') };
  });
}
