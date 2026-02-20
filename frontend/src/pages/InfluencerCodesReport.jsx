import React, { useEffect, useMemo, useState } from 'react';
import { ResponsiveContainer, LineChart, Line, CartesianGrid, XAxis, YAxis, Tooltip } from 'recharts';
import { getApiBaseUrl, joinUrl } from '../services/apiBaseUrl';
import SearchBar from '../components/SearchBar';
import { fuzzyMatch } from '../utils/search';

const hashString = (value) => {
  let hash = 2166136261;
  for (let i = 0; i < value.length; i += 1) {
    hash ^= value.charCodeAt(i);
    hash = Math.imul(hash, 16777619);
  }
  return hash >>> 0;
};

const seededFloat = (seed) => {
  let x = seed;
  x ^= x << 13;
  x ^= x >>> 17;
  x ^= x << 5;
  return ((x >>> 0) % 1000) / 1000;
};

export const generateMockInfluencerAnalytics = (codes, rangeDays, thresholdCents) => {
  const today = new Date();
  const per_code = [];
  const timeseries = [];

  const cleanedCodes = (codes || []).map((row) => ({
    name: row.name || row.influencer_name || row.influencer || 'Unknown',
    code: String(row.code || row.referral_code || '').trim(),
    status: (row.status || 'inactive').toLowerCase()
  })).filter((row) => row.code);

  const perCodeTotals = cleanedCodes.map((row) => {
    const seedBase = hashString(row.code);
    const active = row.status === 'active';
    const baseUsage = active ? Math.round(8 + seededFloat(seedBase) * 24) : Math.round(seededFloat(seedBase) * 2);
    const avgOrder = Math.round((19 + seededFloat(seedBase + 7) * 40) * 100);
    const usage = baseUsage * Math.max(1, Math.round(rangeDays / 7));
    const revenue_cents = usage * avgOrder;
    const commission_cents = Math.max(0, revenue_cents - thresholdCents) * 0.3;
    return {
      name: row.name,
      code: row.code,
      status: row.status,
      usage_count: usage,
      revenue_cents,
      commission_cents: Math.round(commission_cents),
      avg_order_cents: avgOrder,
    };
  });

  for (let i = rangeDays - 1; i >= 0; i -= 1) {
    const date = new Date(today);
    date.setDate(today.getDate() - i);
    let total_uses = 0;
    let total_revenue = 0;
    let total_commission = 0;

    perCodeTotals.forEach((row) => {
      const seed = hashString(`${row.code}:${date.toISOString().slice(0, 10)}`);
      const active = row.status === 'active';
      const dailyUsage = active ? Math.max(0, Math.round(1 + seededFloat(seed) * 4)) : 0;
      const revenue = dailyUsage * row.avg_order_cents;
      const commission = Math.max(0, revenue - thresholdCents) * 0.3;
      total_uses += dailyUsage;
      total_revenue += revenue;
      total_commission += commission;
    });

    timeseries.push({
      date: date.toISOString().slice(0, 10),
      total_uses,
      total_revenue_cents: Math.round(total_revenue),
      total_commission_cents: Math.round(total_commission),
    });
  }

  const kpis = perCodeTotals.reduce((acc, row) => {
    acc.active_codes += row.status === 'active' ? 1 : 0;
    acc.total_uses += row.usage_count;
    acc.total_revenue_cents += row.revenue_cents;
    acc.total_commission_cents += row.commission_cents;
    return acc;
  }, {
    active_codes: 0,
    total_uses: 0,
    total_revenue_cents: 0,
    total_commission_cents: 0,
  });

  per_code.push(...perCodeTotals);

  return { kpis, timeseries, per_code };
};

const formatCurrency = (cents) => {
  const amount = Number(cents || 0) / 100;
  return `$${amount.toFixed(2)}`;
};

const InfluencerCodesReport = ({
  codes = [],
  thresholdCents = 0,
  useMock,
  onToggleMock,
  range,
  onRangeChange,
  mockAnalytics
}) => {
  const apiBaseUrl = getApiBaseUrl();
  const token = useMemo(
    () => localStorage.getItem('cryptoai_access_token') || localStorage.getItem('access_token') || '',
    []
  );
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [data, setData] = useState(null);
  const [searchInput, setSearchInput] = useState('');
  const [searchQuery, setSearchQuery] = useState('');
  const debouncedSearch = searchQuery;

  const rangeDays = useMemo(() => {
    if (range === '7d') return 7;
    if (range === '30d') return 30;
    return 90;
  }, [range]);

  useEffect(() => {
    let active = true;
    const load = async () => {
      setError('');
      setLoading(true);
      try {
        if (useMock) {
          if (active) setData(mockAnalytics || generateMockInfluencerAnalytics(codes, rangeDays, thresholdCents));
          return;
        }

        const url = joinUrl(apiBaseUrl, `/v1/admin/influencer-codes/analytics?range=${rangeDays}`);
        const res = await fetch(url, {
          credentials: 'include',
          headers: token ? { Authorization: `Bearer ${token}` } : {},
        });
        if (!res.ok) {
          const body = await res.text();
          throw new Error(`HTTP ${res.status} ${res.statusText}${body ? ` - ${body}` : ''}`);
        }
        const payload = await res.json();
        if (active) setData(payload);
      } catch (err) {
        if (active) {
          setError(err.message || 'Failed to load influencer codes.');
          setData(null);
        }
      } finally {
        if (active) setLoading(false);
      }
    };
    load();
    return () => {
      active = false;
    };
  }, [apiBaseUrl, rangeDays, useMock, mockAnalytics, codes, thresholdCents]);

  const filteredMockAnalytics = useMemo(() => {
    if (!useMock || !debouncedSearch) return null;
    const filteredCodes = codes.filter((row) =>
      fuzzyMatch(
        debouncedSearch,
        row.name,
        row.code || row.referral_code,
        row.status
      )
    );
    return generateMockInfluencerAnalytics(filteredCodes, rangeDays, thresholdCents);
  }, [useMock, debouncedSearch, codes, rangeDays, thresholdCents]);

  const filteredData = useMemo(() => {
    if (!data) return null;
    if (useMock) {
      return filteredMockAnalytics || data;
    }
    if (!debouncedSearch) return data;
    const perCode = (data.per_code || data.top_codes || []).filter((row) =>
      fuzzyMatch(
        debouncedSearch,
        row.code,
        row.influencer_name || row.name,
        row.status
      )
    );
    const totalUses = perCode.reduce((sum, row) => sum + (row.usage_count || 0), 0);
    const totalRevenue = perCode.reduce((sum, row) => sum + (row.revenue_cents || 0), 0);
    const totalCommission = perCode.reduce((sum, row) => sum + (row.commission_cents || 0), 0);
    const activeCodes = perCode.reduce((sum, row) => sum + (row.status === 'active' ? 1 : 0), 0);
    const ratio = data.kpis?.total_uses ? Math.min(1, totalUses / data.kpis.total_uses) : 0;
    const timeseries = (data.timeseries || []).map((row) => ({
      ...row,
      total_uses: Math.round((row.total_uses || 0) * ratio),
      total_revenue_cents: Math.round((row.total_revenue_cents || 0) * ratio),
      total_commission_cents: Math.round((row.total_commission_cents || 0) * ratio),
    }));
    return {
      ...data,
      kpis: {
        active_codes: activeCodes,
        total_uses: totalUses,
        total_revenue_cents: totalRevenue,
        total_commission_cents: totalCommission,
      },
      timeseries,
      per_code: perCode,
    };
  }, [data, useMock, debouncedSearch, filteredMockAnalytics]);

  return (
    <section className="bg-card border border-border rounded-xl p-6 space-y-4">
      <div className="flex flex-col lg:flex-row lg:items-start lg:justify-between gap-4">
        <div className="flex flex-col md:flex-row md:items-center gap-3">
          <div>
            <h2 className="text-lg font-semibold">Influencer Codes</h2>
            <p className="text-xs text-muted-foreground">Code usage, conversions, and commission preview.</p>
          </div>
          <SearchBar
            value={searchInput}
            onValueChange={setSearchInput}
            onSearch={() => setSearchQuery(searchInput)}
            placeholder="Search code, influencer..."
            className="md:w-80"
          />
        </div>
        <div className="flex items-center gap-3">
          <div className="flex items-center gap-2 text-xs text-muted-foreground">
            <span>Mock data</span>
            <button
              className={`relative w-10 h-5 rounded-full transition ${useMock ? 'bg-emerald-500' : 'bg-border'}`}
              onClick={onToggleMock}
              aria-label="Toggle mock influencer analytics"
            >
              <span
                className={`absolute top-0.5 left-0.5 h-4 w-4 rounded-full bg-white transition ${
                  useMock ? 'translate-x-5' : ''
                }`}
              />
            </button>
          </div>
            <select
              className="px-3 py-2 border border-border rounded-md bg-background text-sm"
              value={range}
              onChange={(e) => onRangeChange(e.target.value)}
            >
            <option value="7d">Last 7 days</option>
            <option value="30d">Last 30 days</option>
            <option value="90d">Last 90 days</option>
          </select>
        </div>
      </div>

      {error && (
        <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-2 rounded text-sm">
          {error}
        </div>
      )}

      {loading ? (
        <div className="text-sm text-muted-foreground">Loading influencer analytics...</div>
      ) : (
        <>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="bg-background border border-border rounded-xl p-4">
              <div className="text-xs uppercase tracking-wide text-muted-foreground">Active Codes</div>
              <div className="text-2xl font-semibold">{filteredData?.kpis?.active_codes || 0}</div>
            </div>
            <div className="bg-background border border-border rounded-xl p-4">
              <div className="text-xs uppercase tracking-wide text-muted-foreground">Total Uses</div>
              <div className="text-2xl font-semibold">{filteredData?.kpis?.total_uses || 0}</div>
            </div>
            <div className="bg-background border border-border rounded-xl p-4">
              <div className="text-xs uppercase tracking-wide text-muted-foreground">Estimated Commission</div>
              <div className="text-2xl font-semibold">
                {formatCurrency(filteredData?.kpis?.total_commission_cents)}
              </div>
            </div>
          </div>

          <div className="text-xs text-muted-foreground">
            Range: {range === '7d' ? 'Last 7 days' : range === '30d' ? 'Last 30 days' : 'Last 90 days'}
          </div>

          <div className="bg-background border border-border rounded-xl p-4">
            <div className="text-xs uppercase tracking-wide text-muted-foreground mb-2">Code Usage Trend</div>
            {filteredData?.timeseries?.length ? (
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={filteredData.timeseries} margin={{ top: 8, right: 16, left: 0, bottom: 8 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.2)" />
                    <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip formatter={(value) => value} labelFormatter={(label) => `Date: ${label}`} />
                    <Line type="monotone" dataKey="total_uses" stroke="#22c55e" strokeWidth={2} dot={false} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <div className="text-sm text-muted-foreground">
                {useMock ? 'No mock data available.' : 'Enable mock data or configure analytics endpoint.'}
              </div>
            )}
          </div>

          <div className="overflow-x-auto">
            <table className="min-w-full text-sm">
              <thead className="text-muted-foreground">
                <tr className="border-b border-border">
                  <th className="text-left py-2">Code</th>
                  <th className="text-left py-2">Influencer</th>
                  <th className="text-right py-2">Usage</th>
                  <th className="text-right py-2">Revenue</th>
                  <th className="text-right py-2">Commission</th>
                </tr>
              </thead>
              <tbody>
                {(filteredData?.per_code || filteredData?.top_codes || []).map((row) => (
                  <tr key={row.code} className="border-b border-border/60">
                    <td className="py-2 font-mono">{row.code}</td>
                    <td className="py-2">{row.influencer_name || row.name || '-'}</td>
                    <td className="py-2 text-right">{row.usage_count || 0}</td>
                    <td className="py-2 text-right">{formatCurrency(row.revenue_cents)}</td>
                    <td className="py-2 text-right">{formatCurrency(row.commission_cents)}</td>
                  </tr>
                ))}
                {!filteredData?.top_codes?.length && !filteredData?.per_code?.length && (
                  <tr>
                    <td className="py-4 text-center text-muted-foreground" colSpan={5}>
                      No results found.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </>
      )}
    </section>
  );
};

export default InfluencerCodesReport;
