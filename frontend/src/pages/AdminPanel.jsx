import React, { useEffect, useMemo, useState } from 'react';
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis
} from 'recharts';
import { getApiBaseUrl, joinUrl } from '../services/apiBaseUrl';
import InfluencerCodesReport, { generateMockInfluencerAnalytics } from './InfluencerCodesReport';
import SearchBar from '../components/SearchBar';
import { fuzzyMatch } from '../utils/search';

const MOCK_USERS = [
  {
    user_id: 1001,
    username: 'demo_admin',
    email: 'demo_admin@example.com',
    role: 'admin',
    full_name: 'Demo Admin',
    is_active: true,
    referral_code_used: null,
    referred_influencer_name: null,
    created_at: new Date().toISOString()
  },
  {
    user_id: 1002,
    username: 'alice_demo',
    email: 'alice@example.com',
    role: 'admin',
    full_name: 'Alice Demo',
    is_active: true,
    referral_code_used: 'EMRE01',
    referred_influencer_name: 'Emre',
    created_at: new Date(Date.now() - 86400000 * 3).toISOString()
  },
  {
    user_id: 1003,
    username: 'bob_demo',
    email: 'bob@example.com',
    role: 'admin',
    full_name: 'Bob Demo',
    is_active: true,
    referral_code_used: 'RAIYAN01',
    referred_influencer_name: 'Raiyan',
    created_at: new Date(Date.now() - 86400000 * 9).toISOString()
  }
];

const MOCK_INFLUENCER_CODES = [
  { influencer_id: 101, influencer_name: 'Emre', code: 'EMRE01', status: 'active', usage_count: 12, total_revenue_cents: 156000, commission_cents: 22800 },
  { influencer_id: 102, influencer_name: 'Raiyan', code: 'RAIYAN01', status: 'active', usage_count: 8, total_revenue_cents: 91000, commission_cents: 12300 },
  { influencer_id: 103, influencer_name: 'Hunter', code: 'HUNTER01', status: 'inactive', usage_count: 2, total_revenue_cents: 11000, commission_cents: 0 }
];

const formatReadableError = (message) => {
  if (!message) return '';
  if (message.includes('Failed to fetch')) {
    return `${message} Possible causes: backend not running, wrong API host, or CORS/network blocked.`;
  }
  return message;
};

const SectionHeader = ({ title, subtitle, onRefresh = null, right = null }) => (
  <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-3">
    <div>
      <h2 className="text-lg font-semibold">{title}</h2>
      {subtitle && <p className="text-xs text-muted-foreground">{subtitle}</p>}
    </div>
    <div className="flex items-center gap-2">
      {right}
      {typeof onRefresh === 'function' && (
        <button
          type="button"
          className="px-3 py-2 text-xs border border-border rounded-md hover:bg-muted/40 transition"
          onClick={onRefresh}
        >
          Refresh
        </button>
      )}
    </div>
  </div>
);

const SectionLoading = ({ label }) => (
  <div className="rounded-lg border border-dashed border-border p-4 text-sm text-muted-foreground">
    {label}
  </div>
);

const SectionEmpty = ({ label }) => (
  <div className="rounded-lg border border-dashed border-border p-4 text-sm text-muted-foreground">
    {label}
  </div>
);

const AdminPanel = () => {
  const apiBaseUrl = getApiBaseUrl();
  const adminApiBaseUrl = useMemo(() => {
    const trimmed = (apiBaseUrl || '').replace(/\/+$/, '');
    if (trimmed.endsWith('/api')) {
      return trimmed.slice(0, -4);
    }
    return trimmed;
  }, [apiBaseUrl]);

  const token = useMemo(
    () => localStorage.getItem('cryptoai_access_token') || localStorage.getItem('access_token'),
    []
  );

  const [users, setUsers] = useState([]);
  const [influencers, setInfluencers] = useState([]);
  const [revenueReport, setRevenueReport] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [sectionErrors, setSectionErrors] = useState({
    users: '',
    influencers: '',
    revenue: ''
  });

  const [newInfluencer, setNewInfluencer] = useState({ name: '', referral_code: '' });
  const [newUser, setNewUser] = useState({ username: '', email: '', password: '' });
  const [thresholdInput, setThresholdInput] = useState('0');
  const [selectedInfluencer, setSelectedInfluencer] = useState(null);
  const [influencerUsers, setInfluencerUsers] = useState([]);
  const [influencerUsersLoading, setInfluencerUsersLoading] = useState(false);
  const [influencerUsersError, setInfluencerUsersError] = useState('');
  const [influencerUserSearch, setInfluencerUserSearch] = useState('');
  const [editUser, setEditUser] = useState(null);
  const [editInfluencer, setEditInfluencer] = useState(null);
  const [revenueRange, setRevenueRange] = useState('30d');

  const [useMockRevenue, setUseMockRevenue] = useState(
    () => localStorage.getItem('admin_use_mock_revenue') === 'true' || !token
  );
  const [influencerRange, setInfluencerRange] = useState('30d');
  const [useMockInfluencers, setUseMockInfluencers] = useState(
    () => localStorage.getItem('admin_mock_influencers') === 'true' || !token
  );
  const [useMockUsers, setUseMockUsers] = useState(
    () => localStorage.getItem('admin_mock_users') === 'true' || !token
  );

  const [influencerSearchInput, setInfluencerSearchInput] = useState('');
  const [influencerSearchQuery, setInfluencerSearchQuery] = useState('');
  const [userSearchInput, setUserSearchInput] = useState('');
  const [userSearchQuery, setUserSearchQuery] = useState('');
  const [revenueSearchInput, setRevenueSearchInput] = useState('');
  const [revenueSearchQuery, setRevenueSearchQuery] = useState('');
  const [activeSectionRefresh, setActiveSectionRefresh] = useState('');

  const headers = useMemo(() => ({
    'Content-Type': 'application/json',
    ...(token ? { Authorization: `Bearer ${token}` } : {})
  }), [token]);

  const thresholdCents = useMemo(() => {
    const parsed = Number(thresholdInput);
    if (Number.isNaN(parsed) || parsed < 0) return 0;
    return Math.round(parsed * 100);
  }, [thresholdInput]);

  const formatCurrency = (cents) => {
    const amount = Number(cents || 0) / 100;
    return `$${amount.toFixed(2)}`;
  };

  const rangeDays = useMemo(() => {
    if (revenueRange === '7d') return 7;
    if (revenueRange === '30d') return 30;
    return 90;
  }, [revenueRange]);

  const influencerRangeDays = useMemo(() => {
    if (influencerRange === '7d') return 7;
    if (influencerRange === '30d') return 30;
    return 90;
  }, [influencerRange]);

  const debouncedInfluencerSearch = influencerSearchQuery;
  const debouncedUserSearch = userSearchQuery;
  const debouncedRevenueSearch = revenueSearchQuery;

  const mockInfluencerAnalytics = useMemo(() => {
    if (!useMockInfluencers) return null;
    return generateMockInfluencerAnalytics(
      influencers.map((row) => ({
        name: row.name,
        code: row.referral_code,
        status: row.status
      })),
      influencerRangeDays,
      thresholdCents
    );
  }, [useMockInfluencers, influencers, influencerRangeDays, thresholdCents]);

  const influencerTableRows = useMemo(() => {
    if (!useMockInfluencers) return influencers;
    return influencers.map((base) => {
      const match = mockInfluencerAnalytics?.per_code?.find((row) => row.code === base.referral_code);
      return {
        ...base,
        usage_count: match?.usage_count ?? 0,
        total_revenue_cents: match?.revenue_cents ?? 0,
        commission_cents: match?.commission_cents ?? 0
      };
    });
  }, [useMockInfluencers, influencers, mockInfluencerAnalytics]);

  const filteredInfluencerRows = useMemo(() => {
    if (!debouncedInfluencerSearch) return influencerTableRows;
    return influencerTableRows.filter((row) =>
      fuzzyMatch(debouncedInfluencerSearch, row.name, row.referral_code, row.status)
    );
  }, [debouncedInfluencerSearch, influencerTableRows]);

  const filteredUsers = useMemo(() => {
    if (!debouncedUserSearch) return users;
    return users.filter((user) =>
      fuzzyMatch(
        debouncedUserSearch,
        user.full_name,
        user.username,
        user.email,
        user.user_id,
        user.role,
        user.referral_code_used
      )
    );
  }, [debouncedUserSearch, users]);

  const filteredRevenueDaily = useMemo(() => {
    const daily = revenueReport?.daily || [];
    if (!debouncedRevenueSearch) return daily;
    return daily.filter((row) =>
      fuzzyMatch(debouncedRevenueSearch, row.date, row.revenue_cents, row.transactions)
    );
  }, [debouncedRevenueSearch, revenueReport]);

  const filteredRevenueByPlan = useMemo(() => {
    const byPlan = revenueReport?.by_plan || [];
    if (!debouncedRevenueSearch) return byPlan;
    return byPlan.filter((plan) =>
      fuzzyMatch(debouncedRevenueSearch, plan.plan_key, plan.count, plan.revenue_cents)
    );
  }, [debouncedRevenueSearch, revenueReport]);

  const filteredRevenueSummary = useMemo(() => {
    if (!filteredRevenueDaily.length) return revenueReport?.summary;
    const totals = filteredRevenueDaily.reduce((acc, row) => {
      acc.total_revenue_cents += Number(row.revenue_cents || 0);
      acc.successful_transactions += Number(row.transactions || 0);
      return acc;
    }, { total_revenue_cents: 0, successful_transactions: 0 });
    return totals;
  }, [filteredRevenueDaily, revenueReport]);

  const sectionState = useMemo(() => ({
    influencers: {
      loading: loading && activeSectionRefresh !== 'users' && activeSectionRefresh !== 'revenue',
      error: sectionErrors.influencers,
      empty: !loading && !sectionErrors.influencers && filteredInfluencerRows.length === 0,
    },
    users: {
      loading: loading && activeSectionRefresh === 'users',
      error: sectionErrors.users,
      empty: !loading && !sectionErrors.users && filteredUsers.length === 0,
    },
    revenue: {
      loading: loading && activeSectionRefresh === 'revenue',
      error: sectionErrors.revenue,
      empty: !loading && !sectionErrors.revenue && filteredRevenueByPlan.length === 0,
    }
  }), [
    loading,
    activeSectionRefresh,
    sectionErrors,
    filteredInfluencerRows.length,
    filteredUsers.length,
    filteredRevenueByPlan.length
  ]);

  const mockRevenueReport = useMemo(() => {
    const today = new Date();
    const daily = [];
    const base = revenueRange === '7d' ? 12000 : revenueRange === '30d' ? 18000 : 22000;
    let total = 0;
    let txCount = 0;

    for (let i = rangeDays - 1; i >= 0; i -= 1) {
      const date = new Date(today);
      date.setDate(today.getDate() - i);
      const seed = (date.getDate() * 13 + date.getMonth() * 7 + date.getFullYear()) % 17;
      const variance = (seed - 8) * 750;
      const revenue = Math.max(2500, base + variance + i * 120);
      const transactions = Math.max(3, Math.round(revenue / 4200));
      total += revenue;
      txCount += transactions;
      daily.push({
        date: date.toISOString().slice(0, 10),
        revenue_cents: Math.round(revenue),
        transactions
      });
    }

    const by_plan = [
      { plan_key: 'basic_monthly', count: Math.round(txCount * 0.55), revenue_cents: Math.round(total * 0.38) },
      { plan_key: 'basic_yearly', count: Math.round(txCount * 0.22), revenue_cents: Math.round(total * 0.34) },
      { plan_key: 'premium_monthly', count: Math.round(txCount * 0.18), revenue_cents: Math.round(total * 0.2) },
      { plan_key: 'enterprise', count: Math.max(1, Math.round(txCount * 0.05)), revenue_cents: Math.round(total * 0.08) }
    ];

    return {
      summary: {
        total_revenue_cents: total,
        successful_transactions: txCount
      },
      by_plan,
      daily
    };
  }, [rangeDays, revenueRange]);

  const readResponseError = async (res) => {
    let bodyText = '';
    try {
      bodyText = await res.text();
    } catch (err) {
      bodyText = '';
    }
    const detail = bodyText ? ` - ${bodyText}` : '';
    return `HTTP ${res.status} ${res.statusText}${detail} (${res.url || 'unknown url'})`;
  };

  const fetchJson = async (url, options = {}) => {
    let res;
    try {
      res = await fetch(url, {
        credentials: 'include',
        ...options
      });
    } catch (networkError) {
      throw new Error(`Failed to fetch ${url}. Check backend status and browser network access.`);
    }
    if (!res.ok) {
      throw new Error(await readResponseError(res));
    }
    return res.json();
  };

  const normalizeInfluencerRow = (row) => {
    const code = (row.code ?? row.referral_code ?? '').toString();
    const status = row.status ?? (row.is_active ? 'active' : 'inactive');
    const name = row.influencer_name ?? row.name ?? 'Unknown';

    // Important: id is the code now (no numeric IDs)
    return {
      id: code,
      name,
      referral_code: code,
      status,
      usage_count: Number(row.usage_count || 0),
      total_revenue_cents: Number(row.total_revenue_cents || 0),
      commission_cents: Number(row.commission_cents || 0),
    };
  };

  const fetchAdminData = async (
    nextThresholdCents = thresholdCents,
    nextUseMock = useMockRevenue,
    nextUseMockInfluencers = useMockInfluencers,
    nextUseMockUsers = useMockUsers,
    refreshScope = ''
  ) => {
    setActiveSectionRefresh(refreshScope);
    setLoading(true);
    setError('');
    setSuccess('');
    setSectionErrors({ users: '', influencers: '', revenue: '' });

    try {
      const usersUrl = joinUrl(adminApiBaseUrl, '/v1/admin/users');
      const influencerCodesUrl = joinUrl(adminApiBaseUrl, '/v1/admin/influencer-codes');
      const influencersFallbackUrl = joinUrl(
        adminApiBaseUrl,
        `/v1/admin/influencers?commission_threshold_cents=${nextThresholdCents}`
      );
      const revenueUrl = joinUrl(adminApiBaseUrl, '/v1/admin/revenue');
      const revenueFallbackUrl = joinUrl(adminApiBaseUrl, '/v1/admin/revenue-report');

      const usersDataPromise = nextUseMockUsers
        ? Promise.resolve({ users: MOCK_USERS })
        : fetchJson(usersUrl, { headers });

      const codesPromise = nextUseMockInfluencers
        ? Promise.resolve({ codes: MOCK_INFLUENCER_CODES })
        : fetchJson(influencerCodesUrl, { headers }).catch(async () =>
            fetchJson(influencersFallbackUrl, { headers })
          );

      const revenueDataPromise = nextUseMock
        ? Promise.resolve(mockRevenueReport)
        : fetchJson(revenueUrl, { headers }).catch(async () =>
            fetchJson(revenueFallbackUrl, { headers })
          );

      const [usersResult, influencersResult, revenueResult] = await Promise.allSettled([
        usersDataPromise,
        codesPromise,
        revenueDataPromise,
      ]);

      const nextSectionErrors = { users: '', influencers: '', revenue: '' };

      if (usersResult.status === 'fulfilled') {
        setUsers(usersResult.value?.users || []);
      } else {
        setUsers([]);
        nextSectionErrors.users = formatReadableError(usersResult.reason?.message || 'Failed to load users.');
      }

      if (influencersResult.status === 'fulfilled') {
        const influencersData = influencersResult.value;
        const rawCodes = Array.isArray(influencersData?.codes)
          ? influencersData.codes
          : Array.isArray(influencersData?.influencers)
            ? influencersData.influencers
            : [];

        const normalizedInfluencers = rawCodes
          .map(normalizeInfluencerRow)
          .filter((r) => r.referral_code);

        setInfluencers(normalizedInfluencers);
      } else {
        setInfluencers([]);
        nextSectionErrors.influencers = formatReadableError(
          influencersResult.reason?.message || 'Failed to load influencer codes.'
        );
      }

      if (revenueResult.status === 'fulfilled') {
        setRevenueReport(revenueResult.value || null);
      } else {
        setRevenueReport(nextUseMock ? mockRevenueReport : null);
        nextSectionErrors.revenue = formatReadableError(
          revenueResult.reason?.message || 'Failed to load revenue report.'
        );
      }

      setSectionErrors(nextSectionErrors);
      if (nextSectionErrors.users && nextSectionErrors.influencers && nextSectionErrors.revenue) {
        setError('Failed to load admin data. You can enable mock toggles to continue demo.');
      }
    } catch (err) {
      setError(formatReadableError(err.message || 'Failed to load admin data'));
    } finally {
      setLoading(false);
      setActiveSectionRefresh('');
    }
  };

  useEffect(() => {
    fetchAdminData(thresholdCents, useMockRevenue, useMockInfluencers, useMockUsers, '');
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const handleCreateInfluencer = async () => {
    if (!newInfluencer.name || !newInfluencer.referral_code) return;
    setError('');
    setSuccess('');

    try {
      const res = await fetch(joinUrl(adminApiBaseUrl, '/v1/admin/influencers'), {
        method: 'POST',
        credentials: 'include',
        headers,
        body: JSON.stringify(newInfluencer)
      });
      if (!res.ok) throw new Error(await readResponseError(res));

      setNewInfluencer({ name: '', referral_code: '' });
      setSuccess('Influencer created successfully.');
      fetchAdminData(thresholdCents, useMockRevenue, useMockInfluencers, useMockUsers, 'influencers');
    } catch (err) {
      setError(err.message || 'Failed to create influencer');
    }
  };

  const handleCreateUser = async () => {
    if (!newUser.username || !newUser.email || !newUser.password) return;
    setError('');
    setSuccess('');

    try {
      const res = await fetch(joinUrl(adminApiBaseUrl, '/v1/admin/users'), {
        method: 'POST',
        credentials: 'include',
        headers,
        body: JSON.stringify(newUser)
      });
      if (!res.ok) throw new Error(await readResponseError(res));
      setNewUser({ username: '', email: '', password: '' });
      setSuccess('User created successfully.');
      fetchAdminData(thresholdCents, useMockRevenue, useMockInfluencers, useMockUsers, 'users');
    } catch (err) {
      setError(err.message || 'Failed to create user');
    }
  };

  const handleUpdateUser = async () => {
    if (!editUser) return;
    setError('');
    setSuccess('');

    try {
      const res = await fetch(joinUrl(adminApiBaseUrl, `/v1/admin/users/${editUser.user_id}`), {
        method: 'PATCH',
        credentials: 'include',
        headers,
        body: JSON.stringify(editUser)
      });
      if (!res.ok) throw new Error(await readResponseError(res));
      setEditUser(null);
      setSuccess('User updated successfully.');
      fetchAdminData(thresholdCents, useMockRevenue, useMockInfluencers, useMockUsers, 'users');
    } catch (err) {
      setError(err.message || 'Failed to update user');
    }
  };

  const handleDeleteUser = async (user) => {
    if (!window.confirm(`Delete user ${user.username}?`)) return;
    setError('');
    setSuccess('');

    try {
      const res = await fetch(joinUrl(adminApiBaseUrl, `/v1/admin/users/${user.user_id}`), {
        method: 'DELETE',
        credentials: 'include',
        headers
      });
      if (!res.ok) throw new Error(await readResponseError(res));
      setSuccess('User deleted.');
      fetchAdminData(thresholdCents, useMockRevenue, useMockInfluencers, useMockUsers, 'users');
    } catch (err) {
      setError(err.message || 'Failed to delete user');
    }
  };

  const handleUpdateInfluencer = async () => {
    if (!editInfluencer) return;
    setError('');
    setSuccess('');

    const code = (editInfluencer.referral_code || '').trim();
    if (!code) {
      setError('Influencer code is required.');
      return;
    }

    try {
      // Backend supports legacy keys: name/referral_code/status
      const payload = {
        name: editInfluencer.name,
        referral_code: editInfluencer.referral_code,
        status: editInfluencer.status
      };

      const res = await fetch(joinUrl(adminApiBaseUrl, `/v1/admin/influencers/${encodeURIComponent(editInfluencer.id)}`), {
        method: 'PATCH',
        credentials: 'include',
        headers,
        body: JSON.stringify(payload)
      });

      if (!res.ok) throw new Error(await readResponseError(res));
      setEditInfluencer(null);
      setSuccess('Influencer updated successfully.');
      fetchAdminData(thresholdCents, useMockRevenue, useMockInfluencers, useMockUsers, 'influencers');
    } catch (err) {
      setError(err.message || 'Failed to update influencer');
    }
  };

  const handleDeleteInfluencer = async (item) => {
    if (!window.confirm(`Delete influencer ${item.name} (${item.referral_code})?`)) return;
    setError('');
    setSuccess('');

    try {
      const res = await fetch(joinUrl(adminApiBaseUrl, `/v1/admin/influencers/${encodeURIComponent(item.referral_code)}`), {
        method: 'DELETE',
        credentials: 'include',
        headers
      });
      if (!res.ok) throw new Error(await readResponseError(res));
      setSuccess('Influencer deleted.');
      fetchAdminData(thresholdCents, useMockRevenue, useMockInfluencers, useMockUsers, 'influencers');
    } catch (err) {
      setError(err.message || 'Failed to delete influencer');
    }
  };

  const handleToggleInfluencer = async (item) => {
    const nextStatus = item.status === 'active' ? 'inactive' : 'active';
    setError('');
    setSuccess('');

    try {
      const res = await fetch(joinUrl(adminApiBaseUrl, `/v1/admin/influencers/${encodeURIComponent(item.referral_code)}`), {
        method: 'PATCH',
        credentials: 'include',
        headers,
        body: JSON.stringify({ status: nextStatus })
      });
      if (!res.ok) throw new Error(await readResponseError(res));
      setSuccess(`Influencer ${nextStatus}.`);
      fetchAdminData(thresholdCents, useMockRevenue, useMockInfluencers, useMockUsers, 'influencers');
    } catch (err) {
      setError(err.message || 'Failed to update influencer status');
    }
  };

  const loadInfluencerUsers = async (item) => {
    setSelectedInfluencer(item);
    setInfluencerUsers([]);
    setInfluencerUsersError('');
    setInfluencerUsersLoading(true);

    try {
      // New route uses influencer_code in path
      const res = await fetch(
        joinUrl(adminApiBaseUrl, `/v1/admin/influencers/${encodeURIComponent(item.referral_code)}/users`),
        { credentials: 'include', headers }
      );
      if (!res.ok) throw new Error(await readResponseError(res));
      const data = await res.json();
      setInfluencerUsers(data.users || []);
    } catch (err) {
      setInfluencerUsersError(err.message || 'Failed to load influencer users');
    } finally {
      setInfluencerUsersLoading(false);
    }
  };

  const filteredInfluencerUsers = useMemo(() => {
    if (!influencerUserSearch) return influencerUsers;
    const needle = influencerUserSearch.toLowerCase();
    return influencerUsers.filter((u) =>
      `${u.username} ${u.email} ${u.full_name || ''}`.toLowerCase().includes(needle)
    );
  }, [influencerUserSearch, influencerUsers]);

  const handleThresholdBlur = () => {
    fetchAdminData(thresholdCents, useMockRevenue, useMockInfluencers, useMockUsers, 'influencers');
  };

  const handleToggleMockRevenue = () => {
    const nextValue = !useMockRevenue;
    setUseMockRevenue(nextValue);
    localStorage.setItem('admin_use_mock_revenue', String(nextValue));
    fetchAdminData(thresholdCents, nextValue, useMockInfluencers, useMockUsers, 'revenue');
  };

  const handleToggleMockInfluencers = () => {
    const nextValue = !useMockInfluencers;
    setUseMockInfluencers(nextValue);
    localStorage.setItem('admin_mock_influencers', String(nextValue));
    fetchAdminData(thresholdCents, useMockRevenue, nextValue, useMockUsers, 'influencers');
  };

  const handleToggleMockUsers = () => {
    const nextValue = !useMockUsers;
    setUseMockUsers(nextValue);
    localStorage.setItem('admin_mock_users', String(nextValue));
    fetchAdminData(thresholdCents, useMockRevenue, useMockInfluencers, nextValue, 'users');
  };

  const refreshInfluencersSection = () =>
    fetchAdminData(thresholdCents, useMockRevenue, useMockInfluencers, useMockUsers, 'influencers');
  const refreshUsersSection = () =>
    fetchAdminData(thresholdCents, useMockRevenue, useMockInfluencers, useMockUsers, 'users');
  const refreshRevenueSection = () =>
    fetchAdminData(thresholdCents, useMockRevenue, useMockInfluencers, useMockUsers, 'revenue');

  useEffect(() => {
    if (useMockRevenue) {
      setRevenueReport(mockRevenueReport);
    }
  }, [mockRevenueReport, useMockRevenue]);

  return (
    <div className="min-h-screen bg-background text-foreground py-10">
      <div className="max-w-6xl mx-auto px-6 space-y-10">
        <div className="space-y-2">
          <h1 className="text-3xl font-bold">Admin Panel</h1>
          <p className="text-muted-foreground text-sm">User management, influencer tracking, revenue reporting.</p>
        </div>

        <div className="bg-muted/30 border border-border rounded-lg px-4 py-3 text-xs text-muted-foreground">
          API base URL: <span className="font-mono text-foreground">{adminApiBaseUrl || '(empty)'}</span>
          <span className="ml-2">Avoid using container hostname in browser mode.</span>
        </div>

        {error && (
          <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded-lg text-sm">
            {formatReadableError(error)}
          </div>
        )}
        {success && (
          <div className="bg-emerald-50 border border-emerald-200 text-emerald-700 px-4 py-3 rounded-lg text-sm">
            {success}
          </div>
        )}

        {loading && !activeSectionRefresh && (
          <div className="text-sm text-muted-foreground">Loading admin data...</div>
        )}

        <section className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="bg-card border border-border rounded-xl p-4">
            <div className="text-xs uppercase tracking-wide text-muted-foreground">Total Revenue</div>
            <div className="text-2xl font-semibold">
              {revenueReport?.summary?.total_revenue_cents
                ? `$${(revenueReport.summary.total_revenue_cents / 100).toFixed(2)}`
                : '$0.00'}
            </div>
            <div className="text-xs text-muted-foreground mt-1">
              Successful transactions: {revenueReport?.summary?.successful_transactions || 0}
            </div>
          </div>
          <div className="bg-card border border-border rounded-xl p-4">
            <div className="text-xs uppercase tracking-wide text-muted-foreground">Influencers</div>
            <div className="text-2xl font-semibold">{influencers.length}</div>
            <div className="text-xs text-muted-foreground mt-1">Active codes in system</div>
          </div>
          <div className="bg-card border border-border rounded-xl p-4">
            <div className="text-xs uppercase tracking-wide text-muted-foreground">Users</div>
            <div className="text-2xl font-semibold">{users.length}</div>
            <div className="text-xs text-muted-foreground mt-1">Most recent 50 users</div>
          </div>
        </section>

        <section className="bg-card border border-border rounded-xl p-6 space-y-4">
          <h2 className="text-lg font-semibold">Create Influencer</h2>
          {useMockInfluencers && (
            <div className="text-xs text-muted-foreground">
              Mock influencer mode is enabled. Write operations are disabled.
            </div>
          )}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            <input
              className="px-3 py-2 border border-border rounded-md bg-background"
              placeholder="Name"
              value={newInfluencer.name}
              onChange={(e) => setNewInfluencer({ ...newInfluencer, name: e.target.value })}
            />
            <input
              className="px-3 py-2 border border-border rounded-md bg-background"
              placeholder="Referral Code"
              value={newInfluencer.referral_code}
              onChange={(e) => setNewInfluencer({ ...newInfluencer, referral_code: e.target.value })}
            />
            <button
              className="px-4 py-2 rounded-md bg-primary text-primary-foreground font-medium"
              onClick={handleCreateInfluencer}
              disabled={useMockInfluencers}
            >
              Add Influencer
            </button>
          </div>
        </section>

        <section className="bg-card border border-border rounded-xl p-6 space-y-4">
          <h2 className="text-lg font-semibold">Create User</h2>
          {useMockUsers && (
            <div className="text-xs text-muted-foreground">
              Mock users mode is enabled. Write operations are disabled.
            </div>
          )}
          <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
            <input
              className="px-3 py-2 border border-border rounded-md bg-background"
              placeholder="Username"
              value={newUser.username}
              onChange={(e) => setNewUser({ ...newUser, username: e.target.value })}
            />
            <input
              className="px-3 py-2 border border-border rounded-md bg-background"
              placeholder="Email"
              value={newUser.email}
              onChange={(e) => setNewUser({ ...newUser, email: e.target.value })}
            />
            <input
              className="px-3 py-2 border border-border rounded-md bg-background"
              placeholder="Password"
              type="password"
              value={newUser.password}
              onChange={(e) => setNewUser({ ...newUser, password: e.target.value })}
            />
            <button
              className="px-4 py-2 rounded-md bg-primary text-primary-foreground font-medium"
              onClick={handleCreateUser}
              disabled={useMockUsers}
            >
              Add User
            </button>
          </div>
        </section>

        <section className="bg-card border border-border rounded-xl p-6 space-y-4">
          <SectionHeader
            title="Influencer Codes"
            subtitle="Manage code status, usage and commission preview."
            onRefresh={refreshInfluencersSection}
            right={(
              <>
                <SearchBar
                  value={influencerSearchInput}
                  onValueChange={setInfluencerSearchInput}
                  onSearch={() => setInfluencerSearchQuery(influencerSearchInput)}
                  placeholder="Search name, code, status..."
                  className="md:w-80"
                />
                <div className="flex items-center gap-2 text-xs text-muted-foreground">
                  <span>Mock data</span>
                  <button
                    className={`relative w-10 h-5 rounded-full transition ${
                      useMockInfluencers ? 'bg-emerald-500' : 'bg-border'
                    }`}
                    onClick={handleToggleMockInfluencers}
                    aria-label="Toggle mock influencer data"
                  >
                    <span
                      className={`absolute top-0.5 left-0.5 h-4 w-4 rounded-full bg-white transition ${
                        useMockInfluencers ? 'translate-x-5' : ''
                      }`}
                    />
                  </button>
                </div>
                <div className="flex items-center gap-2 text-sm">
                  <span className="text-muted-foreground">Commission threshold</span>
                  <input
                    className="px-3 py-2 border border-border rounded-md bg-background w-32"
                    value={thresholdInput}
                    onChange={(e) => setThresholdInput(e.target.value)}
                    onBlur={handleThresholdBlur}
                    placeholder="0"
                  />
                </div>
              </>
            )}
          />

          {sectionState.influencers.error && (
            <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-2 rounded text-sm">
              {sectionState.influencers.error}
            </div>
          )}
          {sectionState.influencers.loading && <SectionLoading label="Loading influencer codes..." />}
          {sectionState.influencers.empty && <SectionEmpty label="No influencer code records found." />}

          <div className="overflow-x-auto">
            <table className="min-w-full text-sm">
              <thead className="text-muted-foreground">
                <tr className="border-b border-border">
                  <th className="text-left py-2">Name</th>
                  <th className="text-left py-2">Code</th>
                  <th className="text-left py-2">Status</th>
                  <th className="text-right py-2">Usage</th>
                  <th className="text-right py-2">Revenue</th>
                  <th className="text-right py-2">Commission</th>
                  <th className="text-right py-2">Actions</th>
                </tr>
              </thead>
              <tbody>
                {filteredInfluencerRows.map((item) => (
                  <tr key={item.id} className="border-b border-border/60 hover:bg-muted/20 transition">
                    <td className="py-2">{item.name}</td>
                    <td className="py-2 font-mono">{item.referral_code}</td>
                    <td className="py-2">{item.status}</td>
                    <td className="py-2 text-right">{item.usage_count}</td>
                    <td className="py-2 text-right">{formatCurrency(item.total_revenue_cents)}</td>
                    <td className="py-2 text-right">{formatCurrency(item.commission_cents)}</td>
                    <td className="py-2 text-right space-x-2">
                      <button
                        className="px-2 py-1 text-xs border border-border rounded"
                        onClick={() => loadInfluencerUsers(item)}
                      >
                        View
                      </button>
                      <button
                        className="px-2 py-1 text-xs border border-border rounded"
                        onClick={() => setEditInfluencer({ ...item })}
                        disabled={useMockInfluencers}
                      >
                        Edit
                      </button>
                      <button
                        className="px-2 py-1 text-xs border border-border rounded"
                        onClick={() => handleDeleteInfluencer(item)}
                        disabled={useMockInfluencers}
                      >
                        Delete
                      </button>
                      {item.status && (
                        <button
                          className="px-2 py-1 text-xs border border-border rounded"
                          onClick={() => handleToggleInfluencer(item)}
                          disabled={useMockInfluencers}
                        >
                          {item.status === 'active' ? 'Disable' : 'Enable'}
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
                {!filteredInfluencerRows.length && (
                  <tr>
                    <td className="py-4 text-center text-muted-foreground" colSpan={7}>
                      No results found.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </section>

        <section className="bg-card border border-border rounded-xl p-6 space-y-4">
          <SectionHeader
            title="Recent Users"
            subtitle="Latest users from the auth table."
            onRefresh={refreshUsersSection}
            right={(
              <>
                <SearchBar
                  value={userSearchInput}
                  onValueChange={setUserSearchInput}
                  onSearch={() => setUserSearchQuery(userSearchInput)}
                  placeholder="Search name, email, id..."
                  className="md:w-80"
                />
                <div className="flex items-center gap-2 text-xs text-muted-foreground">
                  <span>Mock data</span>
                  <button
                    className={`relative w-10 h-5 rounded-full transition ${
                      useMockUsers ? 'bg-emerald-500' : 'bg-border'
                    }`}
                    onClick={handleToggleMockUsers}
                    aria-label="Toggle mock users data"
                  >
                    <span
                      className={`absolute top-0.5 left-0.5 h-4 w-4 rounded-full bg-white transition ${
                        useMockUsers ? 'translate-x-5' : ''
                      }`}
                    />
                  </button>
                </div>
              </>
            )}
          />

          {sectionState.users.error && (
            <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-2 rounded text-sm">
              {sectionState.users.error}
            </div>
          )}
          {sectionState.users.loading && <SectionLoading label="Loading users..." />}
          {sectionState.users.empty && <SectionEmpty label="No user records found." />}

          <div className="overflow-x-auto">
            <table className="min-w-full text-sm">
              <thead className="text-muted-foreground">
                <tr className="border-b border-border">
                  <th className="text-left py-2">Username</th>
                  <th className="text-left py-2">Email</th>
                  <th className="text-left py-2">Role</th>
                  <th className="text-left py-2">Referred?</th>
                  <th className="text-left py-2">Influencer Code</th>
                  <th className="text-left py-2">Influencer</th>
                  <th className="text-left py-2">Status</th>
                  <th className="text-right py-2">Created</th>
                  <th className="text-right py-2">Actions</th>
                </tr>
              </thead>
              <tbody>
                {filteredUsers.map((user) => (
                  <tr key={user.user_id} className="border-b border-border/60 hover:bg-muted/20 transition">
                    <td className="py-2">{user.username}</td>
                    <td className="py-2">{user.email}</td>
                    <td className="py-2">{user.role}</td>
                    <td className="py-2">{user.referral_code_used ? 'Yes' : 'No'}</td>
                    <td className="py-2 font-mono">{user.referral_code_used || '-'}</td>
                    <td className="py-2">{user.referred_influencer_name || '-'}</td>
                    <td className="py-2">{user.is_active ? 'active' : 'inactive'}</td>
                    <td className="py-2 text-right">{new Date(user.created_at).toLocaleDateString()}</td>
                    <td className="py-2 text-right space-x-2">
                      <button
                        className="px-2 py-1 text-xs border border-border rounded"
                        onClick={() => setEditUser({ ...user })}
                        disabled={useMockUsers}
                      >
                        Edit
                      </button>
                      <button
                        className="px-2 py-1 text-xs border border-border rounded"
                        onClick={() => handleDeleteUser(user)}
                        disabled={useMockUsers}
                      >
                        Delete
                      </button>
                    </td>
                  </tr>
                ))}
                {!filteredUsers.length && (
                  <tr>
                    <td className="py-4 text-center text-muted-foreground" colSpan={9}>
                      No results found.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </section>

        {selectedInfluencer && (
          <section className="bg-card border border-border rounded-xl p-6 space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <h2 className="text-lg font-semibold">Influencer Detail</h2>
                <p className="text-xs text-muted-foreground">Code: {selectedInfluencer.referral_code}</p>
              </div>
              <button
                className="px-3 py-2 text-sm border border-border rounded"
                onClick={() => setSelectedInfluencer(null)}
              >
                Back
              </button>
            </div>

            <section className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div className="bg-background border border-border rounded-xl p-4">
                <div className="text-xs uppercase tracking-wide text-muted-foreground">Total Revenue</div>
                <div className="text-2xl font-semibold">{formatCurrency(selectedInfluencer.total_revenue_cents)}</div>
              </div>
              <div className="bg-background border border-border rounded-xl p-4">
                <div className="text-xs uppercase tracking-wide text-muted-foreground">Usage Count</div>
                <div className="text-2xl font-semibold">{selectedInfluencer.usage_count}</div>
              </div>
              <div className="bg-background border border-border rounded-xl p-4">
                <div className="text-xs uppercase tracking-wide text-muted-foreground">Commission</div>
                <div className="text-2xl font-semibold">{formatCurrency(selectedInfluencer.commission_cents)}</div>
                <div className="text-xs text-muted-foreground mt-1">Threshold: {formatCurrency(thresholdCents)}</div>
              </div>
            </section>

            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold">Influencer Users</h3>
              <input
                className="px-3 py-2 border border-border rounded-md bg-background text-sm"
                placeholder="Search users"
                value={influencerUserSearch}
                onChange={(e) => setInfluencerUserSearch(e.target.value)}
              />
            </div>

            {influencerUsersError && (
              <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-2 rounded text-sm">
                {influencerUsersError}
              </div>
            )}

            {influencerUsersLoading ? (
              <div className="text-sm text-muted-foreground">Loading influencer users...</div>
            ) : (
              <div className="overflow-x-auto">
                <table className="min-w-full text-sm">
                  <thead className="text-muted-foreground">
                    <tr className="border-b border-border">
                      <th className="text-left py-2">Username</th>
                      <th className="text-left py-2">Email</th>
                      <th className="text-left py-2">Full name</th>
                      <th className="text-right py-2">Transactions</th>
                      <th className="text-right py-2">Revenue</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filteredInfluencerUsers.map((user) => (
                      <tr key={user.user_id} className="border-b border-border/60 hover:bg-muted/20 transition">
                        <td className="py-2">{user.username}</td>
                        <td className="py-2">{user.email}</td>
                        <td className="py-2">{user.full_name || '-'}</td>
                        <td className="py-2 text-right">{user.transaction_count}</td>
                        <td className="py-2 text-right">{formatCurrency(user.revenue_cents)}</td>
                      </tr>
                    ))}
                    {!filteredInfluencerUsers.length && (
                      <tr>
                        <td className="py-4 text-center text-muted-foreground" colSpan={5}>
                          No users found for this influencer.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        )}

        <section className="bg-card border border-border rounded-xl p-6 space-y-4">
          <SectionHeader
            title="Revenue Report"
            subtitle="Summary, trend and plan split."
            onRefresh={refreshRevenueSection}
            right={(
              <>
                <SearchBar
                  value={revenueSearchInput}
                  onValueChange={setRevenueSearchInput}
                  onSearch={() => setRevenueSearchQuery(revenueSearchInput)}
                  placeholder="Search user, email, transaction id, status..."
                  className="md:w-80"
                />
                <div className="flex items-center gap-2 text-xs text-muted-foreground">
                  <span>Mock data</span>
                  <button
                    className={`relative w-10 h-5 rounded-full transition ${
                      useMockRevenue ? 'bg-emerald-500' : 'bg-border'
                    }`}
                    onClick={handleToggleMockRevenue}
                    aria-label="Toggle mock revenue data"
                  >
                    <span
                      className={`absolute top-0.5 left-0.5 h-4 w-4 rounded-full bg-white transition ${
                        useMockRevenue ? 'translate-x-5' : ''
                      }`}
                    />
                  </button>
                </div>
                <select
                  className="px-3 py-2 border border-border rounded-md bg-background text-sm"
                  value={revenueRange}
                  onChange={(e) => setRevenueRange(e.target.value)}
                >
                  <option value="7d">Last 7 days</option>
                  <option value="30d">Last 30 days</option>
                  <option value="custom">Custom</option>
                </select>
              </>
            )}
          />

          {sectionState.revenue.error && (
            <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-2 rounded text-sm">
              {sectionState.revenue.error}
            </div>
          )}
          {sectionState.revenue.loading && <SectionLoading label="Loading revenue report..." />}
          {sectionState.revenue.empty && <SectionEmpty label="No revenue rows found for current filters." />}

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="bg-background border border-border rounded-xl p-4">
              <div className="text-xs uppercase tracking-wide text-muted-foreground">Total Revenue</div>
              <div className="text-2xl font-semibold">{formatCurrency(filteredRevenueSummary?.total_revenue_cents)}</div>
            </div>
            <div className="bg-background border border-border rounded-xl p-4">
              <div className="text-xs uppercase tracking-wide text-muted-foreground">Successful Transactions</div>
              <div className="text-2xl font-semibold">{filteredRevenueSummary?.successful_transactions || 0}</div>
            </div>
          </div>

          <div className="text-xs text-muted-foreground">
            Range: {revenueRange === 'custom' ? 'Custom (90d mock)' : revenueRange === '7d' ? 'Last 7 days' : 'Last 30 days'}
            {!useMockRevenue && ' (API does not provide daily breakdown)'}
          </div>

          <div className="bg-background border border-border rounded-xl p-4">
            <div className="text-xs uppercase tracking-wide text-muted-foreground mb-2">Revenue Trend</div>
            {useMockRevenue ? (
              filteredRevenueDaily.length ? (
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={filteredRevenueDaily} margin={{ top: 8, right: 16, left: 0, bottom: 8 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.2)" />
                      <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} tickFormatter={(v) => `$${(v / 100).toFixed(0)}`} />
                      <Tooltip formatter={(value) => formatCurrency(value)} labelFormatter={(label) => `Date: ${label}`} />
                      <Line type="monotone" dataKey="revenue_cents" stroke="#38bdf8" strokeWidth={2} dot={false} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <div className="text-sm text-muted-foreground">No results found.</div>
              )
            ) : (
              <div className="text-sm text-muted-foreground">Enable mock data to view the daily revenue chart.</div>
            )}
          </div>

          <div className="overflow-x-auto">
            <table className="min-w-full text-sm">
              <thead className="text-muted-foreground">
                <tr className="border-b border-border">
                  <th className="text-left py-2">Plan</th>
                  <th className="text-right py-2">Count</th>
                  <th className="text-right py-2">Revenue</th>
                </tr>
              </thead>
              <tbody>
                {filteredRevenueByPlan.map((plan) => (
                  <tr key={plan.plan_key} className="border-b border-border/60 hover:bg-muted/20 transition">
                    <td className="py-2">{plan.plan_key}</td>
                    <td className="py-2 text-right">{plan.count}</td>
                    <td className="py-2 text-right">{formatCurrency(plan.revenue_cents)}</td>
                  </tr>
                ))}
                {!filteredRevenueByPlan.length && (
                  <tr>
                    <td className="py-4 text-center text-muted-foreground" colSpan={3}>
                      No results found.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>

          {useMockRevenue && (
            <div className="overflow-x-auto">
              <table className="min-w-full text-sm">
                <thead className="text-muted-foreground">
                  <tr className="border-b border-border">
                    <th className="text-left py-2">Date</th>
                    <th className="text-right py-2">Transactions</th>
                    <th className="text-right py-2">Revenue</th>
                  </tr>
                </thead>
                <tbody>
                  {(revenueReport?.daily || []).map((row) => (
                    <tr key={row.date} className="border-b border-border/60 hover:bg-muted/20 transition">
                      <td className="py-2">{row.date}</td>
                      <td className="py-2 text-right">{row.transactions}</td>
                      <td className="py-2 text-right">{formatCurrency(row.revenue_cents)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <InfluencerCodesReport
          codes={influencers.map((row) => ({
            name: row.name,
            code: row.referral_code,
            status: row.status
          }))}
          thresholdCents={thresholdCents}
          useMock={useMockInfluencers}
          onToggleMock={handleToggleMockInfluencers}
          range={influencerRange}
          onRangeChange={setInfluencerRange}
          mockAnalytics={mockInfluencerAnalytics}
        />
      </div>

      {editUser && (
        <div className="fixed inset-0 bg-black/40 flex items-center justify-center z-50">
          <div className="bg-card border border-border rounded-xl p-6 w-full max-w-md">
            <h3 className="text-lg font-semibold mb-4">Edit User</h3>
            <div className="space-y-3">
              <input
                className="w-full px-3 py-2 border border-border rounded-md bg-background"
                placeholder="Username"
                value={editUser.username || ''}
                onChange={(e) => setEditUser({ ...editUser, username: e.target.value })}
              />
              <input
                className="w-full px-3 py-2 border border-border rounded-md bg-background"
                placeholder="Email"
                value={editUser.email || ''}
                onChange={(e) => setEditUser({ ...editUser, email: e.target.value })}
              />
              <input
                className="w-full px-3 py-2 border border-border rounded-md bg-background"
                placeholder="Full name"
                value={editUser.full_name || ''}
                onChange={(e) => setEditUser({ ...editUser, full_name: e.target.value })}
              />
              <input
                className="w-full px-3 py-2 border border-border rounded-md bg-background"
                placeholder="New password (optional)"
                type="password"
                value={editUser.new_password || ''}
                onChange={(e) => setEditUser({ ...editUser, new_password: e.target.value })}
              />
              <div className="flex items-center justify-between">
                <label className="text-sm text-muted-foreground">Active</label>
                <input
                  type="checkbox"
                  checked={!!editUser.is_active}
                  onChange={(e) => setEditUser({ ...editUser, is_active: e.target.checked })}
                />
              </div>
              <div className="border-t border-border/60 pt-3 space-y-2 text-sm">
                <div className="text-xs uppercase tracking-wide text-muted-foreground">Referral</div>
                <div className="flex items-center justify-between">
                  <span className="text-muted-foreground">Referred?</span>
                  <span>{editUser.referral_code_used ? 'Yes' : 'No'}</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-muted-foreground">Influencer Code</span>
                  <span className="font-mono">{editUser.referral_code_used || '-'}</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-muted-foreground">Influencer</span>
                  <span>{editUser.referred_influencer_name || editUser.referred_influencer_id || '-'}</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-muted-foreground">Referred At</span>
                  <span>{editUser.referred_at ? new Date(editUser.referred_at).toLocaleString() : '-'}</span>
                </div>
              </div>
            </div>
            <div className="flex justify-end gap-2 mt-6">
              <button
                className="px-4 py-2 text-sm border border-border rounded"
                onClick={() => setEditUser(null)}
              >
                Cancel
              </button>
              <button
                className="px-4 py-2 text-sm bg-primary text-primary-foreground rounded"
                onClick={handleUpdateUser}
              >
                Save
              </button>
            </div>
          </div>
        </div>
      )}

      {editInfluencer && (
        <div className="fixed inset-0 bg-black/40 flex items-center justify-center z-50">
          <div className="bg-card border border-border rounded-xl p-6 w-full max-w-md">
            <h3 className="text-lg font-semibold mb-4">Edit Influencer</h3>
            <div className="space-y-3">
              <input
                className="w-full px-3 py-2 border border-border rounded-md bg-background"
                placeholder="Name"
                value={editInfluencer.name || ''}
                onChange={(e) => setEditInfluencer({ ...editInfluencer, name: e.target.value })}
              />
              <input
                className="w-full px-3 py-2 border border-border rounded-md bg-background"
                placeholder="Referral Code"
                value={editInfluencer.referral_code || ''}
                onChange={(e) => setEditInfluencer({
                  ...editInfluencer,
                  referral_code: e.target.value,
                  id: e.target.value // keep id aligned if code changes
                })}
              />
              <input
                className="w-full px-3 py-2 border border-border rounded-md bg-background"
                placeholder="Status"
                value={editInfluencer.status || ''}
                onChange={(e) => setEditInfluencer({ ...editInfluencer, status: e.target.value })}
              />
            </div>
            <div className="flex justify-end gap-2 mt-6">
              <button
                className="px-4 py-2 text-sm border border-border rounded"
                onClick={() => setEditInfluencer(null)}
              >
                Cancel
              </button>
              <button
                className="px-4 py-2 text-sm bg-primary text-primary-foreground rounded"
                onClick={handleUpdateInfluencer}
              >
                Save
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default AdminPanel;