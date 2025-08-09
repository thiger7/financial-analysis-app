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
  const [debouncedSearchQuery, setDebouncedSearchQuery] = useState<string>('');

  // デバウンス機能：入力が止まってから500ms後に検索クエリを更新
  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedSearchQuery(searchQuery);
    }, 500);

    return () => clearTimeout(timer);
  }, [searchQuery]);

  // 検索時のみ企業データを取得（初期表示では取得しない）
  const { data: companies = [], error: companiesError, isLoading: companiesLoading } = useSWR<Company[]>(
    debouncedSearchQuery ? ['search', debouncedSearchQuery] : null,
    async () => {
      if (!debouncedSearchQuery) return [];
      console.log('SWR fetching search:', debouncedSearchQuery);
      try {
        const result = await apiService.searchCompanies(debouncedSearchQuery);
        console.log('SWR result:', result);
        return result;
      } catch (error) {
        console.error('SWR error:', error);
        throw error;
      }
    }
  );

  const handleCompanySelect = (companyName: string) => {
    // 詳細ページに遷移
    window.location.href = `/detail/${encodeURIComponent(companyName)}`;
  };

  const handleCompanySearch = (query: string) => {
    setSearchQuery(query);
  };


  // エラーメッセージ統合とログ出力
  const error = companiesError;
  const loading = companiesLoading;
  
  // デバッグ情報
  console.log('App state:', {
    searchQuery,
    debouncedSearchQuery,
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
