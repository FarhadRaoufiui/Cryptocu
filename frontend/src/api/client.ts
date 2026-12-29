export async function requestJson<T>(
  url: string,
  guard: (value: unknown) => value is T,
  signal?: AbortSignal,
): Promise<T> {
  let response: Response;
  try {
    response = await fetch(url, { signal });
  } catch (error) {
    if (signal?.aborted || (error instanceof DOMException && error.name === 'AbortError')) throw error;
    throw new Error('ارتباط با برنامه برقرار نشد.');
  }

  let value: unknown;
  try {
    value = await response.json();
  } catch {
    throw new Error('پاسخ نامعتبر از برنامه دریافت شد.');
  }
  if (response.ok === false) {
    const message = typeof value === 'object' && value !== null && 'error' in value
      && typeof (value as { error?: unknown }).error === 'string'
      ? (value as { error: string }).error : 'درخواست با خطا روبه‌رو شد.';
    throw new Error(message);
  }
  if (!guard(value)) throw new Error('پاسخ نامعتبر از برنامه دریافت شد.');
  return value;
}
