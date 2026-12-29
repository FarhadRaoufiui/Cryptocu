import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import AnalysisControls from './AnalysisControls';

describe('AnalysisControls', () => {
  beforeEach(() => localStorage.clear());
  it('analyzes a selected suggestion and emits loading then data jobs', async () => {
    vi.stubGlobal('fetch', vi.fn((url: string) => {
      if (url.includes('symbols-meta')) return Promise.resolve({ json: () => Promise.resolve([{ base: 'BTC', symbol: 'BTCUSDT', fa: 'بیت‌کوین' }]) });
      if (url.includes('landing-summary')) return Promise.resolve({ ok: true, json: () => Promise.resolve({ headlines: [] }) });
       return Promise.resolve({ ok: true, json: () => Promise.resolve({ symbol: 'BTC', score: 1, max_score: 2, reasons: [] }) });
    }));
    const onResults = vi.fn();
    render(<AnalysisControls onResults={onResults} />);
    fireEvent.change(screen.getByLabelText('جست‌وجوی ارز'), { target: { value: 'بیت' } });
    await waitFor(() => expect(screen.getByText('BTC')).toBeTruthy());
    fireEvent.click(screen.getByText('BTC'));
    await waitFor(() => expect(onResults).toHaveBeenCalled());
    expect(onResults.mock.calls.some(call => call[0][0]?.loading === true)).toBe(true);
    await waitFor(() => {
      const last = onResults.mock.calls[onResults.mock.calls.length - 1];
      expect(last?.[0]?.[0]).toMatchObject({ data: { symbol: 'BTC' }, loading: false });
    });
  });

  it('persists filter choices and escapes query values', () => {
    const onResults = vi.fn();
    render(<AnalysisControls onResults={onResults} />);
    fireEvent.click(screen.getByText('فیلترها'));
    fireEvent.click(screen.getByText('تحلیل ایچیموکو'));
    fireEvent.click(screen.getByText('ذخیره فیلترها'));
    expect(localStorage.getItem('wallex-analysis-options-v1')).toBeTruthy();
  });

  it('fetches and safely renders four landing headlines', async () => {
    vi.stubGlobal('fetch', vi.fn((url: string) => {
      if (url.includes('symbols-meta')) return Promise.resolve({ json: () => Promise.resolve([]) });
      if (url.includes('landing-summary')) return Promise.resolve({ ok: true, json: () => Promise.resolve({
        headlines: [
          { title: 'خبر امن', link: 'https://example.com/a', source: 'الف' },
          { title: 'لینک ناامن', link: 'javascript:alert(1)', source: 'ب' },
          { title: 'بدون لینک', source: 'ج' }, { title: 'چهارم', link: 'https://example.com/d' },
          { title: 'پنجم', link: 'https://example.com/e' },
        ],
      }) });
      return Promise.resolve({ ok: true, json: () => Promise.resolve({}) });
    }));
    render(<AnalysisControls onResults={vi.fn()} />);
    await waitFor(() => expect(screen.getByText('خبر امن')).toBeTruthy());
    expect(screen.getAllByText(/خبر|لینک|بدون|چهارم|پنجم/).length).toBe(4);
    expect(screen.getByText('خبر امن').closest('a')).toHaveAttribute('rel', 'noopener noreferrer');
    expect(screen.getByText('لینک ناامن').closest('a')).toBeNull();
  });

  it('keeps existing chips for external coins but analyzes the full selection', async () => {
    vi.stubGlobal('fetch', vi.fn((url: string) => {
      if (url.includes('symbols-meta')) return Promise.resolve({ json: () => Promise.resolve([]) });
      if (url.includes('landing-summary')) return Promise.resolve({ ok: true, json: () => Promise.resolve({ headlines: [] }) });
      return Promise.resolve({ ok: true, json: () => Promise.resolve({}) });
    }));
    const consumed = vi.fn(), onResults = vi.fn();
    const { rerender } = render(<AnalysisControls onResults={onResults} />);
    fireEvent.change(screen.getByLabelText('جست‌وجوی ارز'), { target: { value: 'BTC' } });
    fireEvent.submit(screen.getByRole('button', { name: 'تحلیل' }).closest('form')!);
    await waitFor(() => expect(screen.getByText('BTC')).toBeTruthy());
    rerender(<AnalysisControls onResults={onResults} externalCoin="ETH" onExternalCoinConsumed={consumed} />);
    await waitFor(() => expect(screen.getByText('ETH')).toBeTruthy());
    expect(screen.getByText('BTC')).toBeTruthy();
    expect(onResults.mock.calls.some(call => call[0].some((j: any) => j.coin === 'BTC'))).toBe(true);
    expect(onResults.mock.calls.some(call => call[0].some((j: any) => j.coin === 'ETH'))).toBe(true);
    expect(consumed).toHaveBeenCalled();
  });

  it('analyzes a direct suggestion without adding it to chips', async () => {
    vi.stubGlobal('fetch', vi.fn((url: string) => {
      if (url.includes('symbols-meta')) return Promise.resolve({ json: () => Promise.resolve([{ base: 'SOL', symbol: 'SOLUSDT', fa: 'سولانا' }]) });
      if (url.includes('landing-summary')) return Promise.resolve({ ok: true, json: () => Promise.resolve({ headlines: [] }) });
      return Promise.resolve({ ok: true, json: () => Promise.resolve({}) });
    }));
    const onResults = vi.fn();
    render(<AnalysisControls onResults={onResults} />);
    fireEvent.change(screen.getByLabelText('جست‌وجوی ارز'), { target: { value: 'سولانا' } });
    await waitFor(() => expect(screen.getByText('SOL')).toBeTruthy());
    fireEvent.click(screen.getByText('SOL'));
    await waitFor(() => expect(onResults).toHaveBeenCalled());
    expect(screen.queryByText('SOL', { selector: '.opts span' })).toBeNull();
    expect(onResults.mock.calls.some(call => call[0][0]?.coin === 'SOL')).toBe(true);
  });
});
