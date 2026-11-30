export interface SupportedCompany {
  ticker: string;
  name: string;
}

// Mirrors backend/app/core/market_config.py's US_MARKET_TICKERS universe.
export const SUPPORTED_COMPANIES: SupportedCompany[] = [
  { ticker: "NVDA", name: "NVIDIA" }, { ticker: "MSFT", name: "Microsoft" }, { ticker: "AAPL", name: "Apple" }, { ticker: "GOOGL", name: "Alphabet" }, { ticker: "META", name: "Meta Platforms" }, { ticker: "AMZN", name: "Amazon" },
  { ticker: "AMD", name: "Advanced Micro Devices" }, { ticker: "AVGO", name: "Broadcom" }, { ticker: "INTC", name: "Intel" }, { ticker: "QCOM", name: "Qualcomm" },
  { ticker: "JPM", name: "JPMorgan Chase" }, { ticker: "BAC", name: "Bank of America" }, { ticker: "GS", name: "Goldman Sachs" }, { ticker: "MS", name: "Morgan Stanley" },
  { ticker: "LLY", name: "Eli Lilly" }, { ticker: "JNJ", name: "Johnson & Johnson" }, { ticker: "PFE", name: "Pfizer" }, { ticker: "ABBV", name: "AbbVie" },
  { ticker: "WMT", name: "Walmart" }, { ticker: "COST", name: "Costco Wholesale" }, { ticker: "TSLA", name: "Tesla" }, { ticker: "HD", name: "Home Depot" },
  { ticker: "XOM", name: "Exxon Mobil" }, { ticker: "CVX", name: "Chevron" }, { ticker: "CAT", name: "Caterpillar" }, { ticker: "GE", name: "GE Aerospace" },
];

export const SUPPORTED_TICKERS = new Set(SUPPORTED_COMPANIES.map(({ ticker }) => ticker));
