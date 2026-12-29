import { describe, expect, it, vi } from 'vitest';
import { requestJson } from './client';

const object = (v: unknown): v is { ok: true } => !!v && typeof v === 'object' && (v as { ok?: unknown }).ok === true;

describe('requestJson', () => {
  it('returns guarded JSON', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, json: async () => ({ ok: true }) }));
    await expect(requestJson('/x', object)).resolves.toEqual({ ok: true });
  });
  it('uses the Persian API error', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: false, json: async () => ({ error: 'نماد پیدا نشد' }) }));
    await expect(requestJson('/x', object)).rejects.toThrow('نماد پیدا نشد');
  });
  it('rejects malformed JSON and guarded values', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, json: async () => ({ nope: true }) }));
    await expect(requestJson('/x', object)).rejects.toThrow('پاسخ نامعتبر');
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, json: async () => { throw new Error(); } }));
    await expect(requestJson('/x', object)).rejects.toThrow('پاسخ نامعتبر');
  });
  it('translates network failures but preserves aborts', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('offline')));
    await expect(requestJson('/x', object)).rejects.toThrow('ارتباط با برنامه برقرار نشد');
    const controller = new AbortController();
    controller.abort();
    const abort = new DOMException('aborted', 'AbortError');
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(abort));
    await expect(requestJson('/x', object, controller.signal)).rejects.toBe(abort);
  });
});
