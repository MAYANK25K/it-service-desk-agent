export function greeting(hour) {
  if (!Number.isInteger(hour) || hour < 0 || hour > 23) return "Hello";
  if (hour >= 5 && hour < 12) return "Good morning";
  if (hour >= 12 && hour < 17) return "Good afternoon";
  if (hour >= 17 && hour < 22) return "Good evening";
  return "Working late?";
}