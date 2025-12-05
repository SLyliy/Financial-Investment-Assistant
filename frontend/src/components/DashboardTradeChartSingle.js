import React from 'react';
import { motion } from 'framer-motion';
import {
    ComposedChart,
    Area,
    Bar,
    XAxis,
    YAxis,
    CartesianGrid,
    Tooltip,
    Legend,
    ResponsiveContainer,
} from 'recharts';

/**
 * DashboardTradeChartSingle - Reusable component for displaying price and volume data
 * @param {Array} tickerData - Array of ticker data objects with { date, price, volume, timestamp, open, high, low }
 * @param {number} height - Chart height in pixels (default: 500)
 * @param {boolean} showTitle - Whether to show the chart title (default: false)
 * @param {string} title - Chart title text
 * @param {Function} formatPrice - Custom price formatter function
 * @param {Function} formatVolume - Custom volume formatter function
 */
const DashboardTradeChartSingle = ({
    tickerData = [],
    height = 500,
    showTitle = false,
    title = 'Price History & Trading Volume',
    formatPrice,
    formatVolume,
}) => {
    // Default price formatter
    const defaultFormatPrice = (value) => `$${value.toFixed(2)}`;

    // Default volume formatter
    const defaultFormatVolume = (value) => {
        if (value >= 1e9) {
            return `${(value / 1e9).toFixed(2)}B`;
        } else if (value >= 1e6) {
            return `${(value / 1e6).toFixed(2)}M`;
        }
        return value.toLocaleString();
    };

    const priceFormatter = formatPrice || defaultFormatPrice;
    const volumeFormatter = formatVolume || defaultFormatVolume;

    // Custom Tooltip Component
    const CustomTooltip = ({ active, payload, label }) => {
        if (active && payload && payload.length) {
            return (
                <div className="bg-card border border-border p-4 rounded-lg shadow-lg">
                    <p className="text-sm font-semibold text-foreground mb-2">{label}</p>
                    {payload.map((entry, index) => (
                        <p key={index} className="text-sm" style={{ color: entry.color }}>
                            {entry.name}: {entry.name === 'Volume' ? volumeFormatter(entry.value) : priceFormatter(entry.value)}
                        </p>
                    ))}
                </div>
            );
        }
        return null;
    };

    if (!tickerData || tickerData.length === 0) {
        return (
            <div className="bg-card border border-border rounded-xl p-6">
                <p className="text-center text-muted-foreground">No data available</p>
            </div>
        );
    }

    return (
        <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.2 }}
        >
            {showTitle && (
                <h2 className="text-lg font-bold text-foreground mb-4">{title}</h2>
            )}

            <ResponsiveContainer width="100%" height={height}>
                <ComposedChart data={tickerData}>
                    <defs>
                        <linearGradient id="colorPrice" x1="0" y1="0" x2="0" y2="1">
                            <stop offset="5%" stopColor="hsl(var(--primary))" stopOpacity={0.3} />
                            <stop offset="95%" stopColor="hsl(var(--primary))" stopOpacity={0} />
                        </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
                    <XAxis
                        dataKey="date"
                        stroke="hsl(var(--muted-foreground))"
                        style={{ fontSize: '12px' }}
                    />
                    <YAxis
                        yAxisId="left"
                        stroke="hsl(var(--muted-foreground))"
                        style={{ fontSize: '12px' }}
                        tickFormatter={(value) => `$${value.toFixed(0)}`}
                    />
                    <YAxis
                        yAxisId="right"
                        orientation="right"
                        stroke="hsl(var(--muted-foreground))"
                        style={{ fontSize: '12px' }}
                        tickFormatter={volumeFormatter}
                    />
                    <Tooltip content={<CustomTooltip />} />
                    <Legend />
                    <Area
                        yAxisId="left"
                        type="monotone"
                        dataKey="price"
                        name="Price"
                        stroke="hsl(var(--primary))"
                        strokeWidth={2}
                        fill="url(#colorPrice)"
                    />
                    <Bar
                        yAxisId="right"
                        dataKey="volume"
                        name="Volume"
                        fill="hsl(var(--primary))"
                        opacity={0.3}
                    />
                </ComposedChart>
            </ResponsiveContainer>
        </motion.div>
    );
};

export default DashboardTradeChartSingle;
