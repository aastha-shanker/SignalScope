
import axios from "axios";
import { API_BASE_URL } from "./apiConfig";

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    "Content-Type": "application/json",
  },
});

export interface SentimentResponse {
  sentiment: string;
  confidence: number;
  scores: {
    positive: number;
    negative: number;
    neutral: number;
  };
}

export interface NewsArticle {
  article_id: number;
  headline: string;
  source: string;
  article_url: string;
  published_at: string | null;
  ingested_at: string;
  related_ticker: string | null;
  entities: Array<{ ticker: string | null; name: string | null }>;
  sentiment: "positive" | "negative" | "neutral" | null;
  scores: {
    positive: number;
    negative: number;
    neutral: number;
  } | null;
}

export interface NewsResponse {
  count: number;
  articles: NewsArticle[];
}

export const predictSentiment = async (text: string) => {
  const response = await api.post<SentimentResponse>(
    "/sentiment/predict",
    { text }
  );

  return response.data;
};

export const fetchNews = async (
  filters?: {
    ticker?: string;
    sentiment?: string;
    limit?: number;
  }
) => {
  const response = await api.get<NewsResponse>("/news", {
    params: filters,
  });

  return response.data;
};

export default api;
