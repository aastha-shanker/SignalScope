import api from "./api";

export type Sentiment = "positive" | "negative" | "neutral";
export interface AnalysisResult { 
  title:string; 
  source_url?:string; extraction_partial?:boolean; summary:string; what_happened:string; why_it_matters:string; takeaways:string[]; overall:{sentiment:Sentiment; confidence:number; scores:Record<Sentiment,number>}; sentences:Array<{text:string;sentiment:Sentiment;confidence:number;scores:Record<Sentiment,number>}>; metrics:Array<{value:string;context:string}>; entities:Array<{name:string;ticker:string;context:string}>; chart:Array<{name:string;value:number;color:string}>; positive_factors:string[]; risks:string[]; limitations:string[]; }
export const analyzeArticle = async (payload: {text?:string;url?:string;article_id?:number}) => (await api.post<AnalysisResult>("/analysis/article", payload)).data;
