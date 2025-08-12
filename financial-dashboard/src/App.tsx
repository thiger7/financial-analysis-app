import React, { useState, useEffect } from 'react';
import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import useSWR from 'swr';
import { apiService } from './services/api';
import { Company } from './types';
import CompanySelector from './components/CompanySelector';
import CompanyDetail from './pages/CompanyDetail';
import './App.css';

// メインページコンポーネント
const MainPage: React.FC = () => {
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [companies, setCompanies] = useState<Company[]>([]);
  const [companiesLoading, setCompaniesLoading] = useState(false);
  const [companiesError, setCompaniesError] = useState<Error | null>(null);

  const handleCompanySelect = (companyName: string) => {
    // 詳細ページに遷移
    window.location.href = `/detail/${encodeURIComponent(companyName)}`;
  };

  const handleCompanySearch = async (query: string) => {
    if (!query.trim()) {
      setCompanies([]);
      setSearchQuery('');
      return;
    }

    setSearchQuery(query);
    setCompaniesLoading(true);
    setCompaniesError(null);

    try {
      console.log('Manual search:', query);
      const result = await apiService.searchCompanies(query);
      console.log('Manual search result:', result);
      setCompanies(result);
    } catch (error) {
      console.error('Manual search error:', error);
      setCompaniesError(error as Error);
      setCompanies([]);
    } finally {
      setCompaniesLoading(false);
    }
  };


  // エラーメッセージ統合とログ出力
  const error = companiesError;
  const loading = companiesLoading;
  
  // デバッグ情報
  console.log('App state:', {
    searchQuery,
    companiesCount: companies.length,
    companiesError,
    loading
  });

  return (
    <>
      <header className="App-header">
        <h1>財務分析ダッシュボード</h1>
        <p>日本企業の財務データ分析・可視化システム</p>
      </header>

      <main className="App-main">
        {error && (
          <div className="error-message">
            <p>⚠️ {error.message || 'データの取得に失敗しました'}</p>
          </div>
        )}

        <CompanySelector
          companies={companies}
          onCompanySelect={handleCompanySelect}
          onCompanySearch={handleCompanySearch}
          loading={loading}
          searchQuery={searchQuery}
        />
      </main>
    </>
  );
};

function App() {
  return (
    <Router>
      <div className="App">
        <Routes>
          <Route path="/" element={<MainPage />} />
          <Route path="/detail/:companyName" element={<CompanyDetail />} />
        </Routes>
      </div>
    </Router>
  );
}

export default App;
