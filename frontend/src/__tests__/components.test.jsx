import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import PromptStrategySelector from '../components/common/PromptStrategySelector';
import StatCard from '../components/common/StatCard';
import StatusBadge from '../components/common/StatusBadge';
import EmptyState from '../components/common/EmptyState';
import MarkdownRenderer from '../components/common/MarkdownRenderer';
import PaperCard from '../components/papers/PaperCard';
import LoginPage from '../pages/LoginPage';
import RegisterPage from '../pages/RegisterPage';
import { BookOpen } from 'lucide-react';

const mockLoginAccount = jest.fn();
const mockRegisterAccount = jest.fn();

jest.mock('../context/ResearchContext', () => ({
  useResearch: () => ({
    isAuthenticated: false,
    authReady: true,
    loginAccount: mockLoginAccount,
    registerAccount: mockRegisterAccount,
  }),
}));

describe('Research Nexus UI Components', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  test('PromptStrategySelector renders all five prompt techniques and shows role selector for Role-Based', () => {
    const onTechniqueChange = jest.fn();
    const onRoleChange = jest.fn();

    const { rerender } = render(
      <PromptStrategySelector
        technique="zero_shot"
        onTechniqueChange={onTechniqueChange}
        role="research_assistant"
        onRoleChange={onRoleChange}
        compact
      />
    );

    const techSelect = screen.getByLabelText('Prompting technique');
    expect(screen.getByRole('option', { name: 'Zero-Shot Prompting' })).toBeInTheDocument();
    expect(screen.getByRole('option', { name: 'Few-Shot Prompting' })).toBeInTheDocument();
    expect(screen.getByRole('option', { name: 'Role-Based Prompting' })).toBeInTheDocument();
    expect(screen.getByRole('option', { name: 'Contextual (RAG Grounded)' })).toBeInTheDocument();
    expect(screen.getByRole('option', { name: 'Structured Output' })).toBeInTheDocument();
    expect(screen.queryByLabelText('Academic role persona')).not.toBeInTheDocument();

    fireEvent.change(techSelect, { target: { value: 'role_based' } });
    expect(onTechniqueChange).toHaveBeenCalledWith('role_based');

    rerender(
      <PromptStrategySelector
        technique="role_based"
        onTechniqueChange={onTechniqueChange}
        role="research_assistant"
        onRoleChange={onRoleChange}
        compact
      />
    );
    const roleSelect = screen.getByLabelText('Academic role persona');
    expect(roleSelect).toBeInTheDocument();
    fireEvent.change(roleSelect, { target: { value: 'scientific_reviewer' } });
    expect(onRoleChange).toHaveBeenCalledWith('scientific_reviewer');
  });

  test('StatCard, StatusBadge, EmptyState, and PaperCard display academic metadata cleanly', () => {
    render(
      <MemoryRouter>
        <StatCard label="Uploaded Papers" value={12} subtitle="8 search ready" icon={BookOpen} />
        <StatusBadge tone="emerald">Search Ready</StatusBadge>
        <EmptyState
          icon={BookOpen}
          title="No items found"
          description="Upload a paper to get started."
        />
        <PaperCard
          paper={{
            id: 1,
            title: 'Source-Grounded Academic RAG',
            authors: 'A. Sharma',
            year: '2025',
            venue: 'JAAC',
            abstract: 'Evaluates 900-char overlapping chunks.',
            fileType: 'PDF',
            pageCount: 2,
            processingStatus: 'indexed',
            starred: false,
          }}
          onSelect={jest.fn()}
          onToggleStar={jest.fn()}
        />
      </MemoryRouter>
    );

    expect(screen.getByText('Uploaded Papers')).toBeInTheDocument();
    expect(screen.getByText('12')).toBeInTheDocument();
    expect(screen.getByText('No items found')).toBeInTheDocument();
    expect(screen.getByText('Source-Grounded Academic RAG')).toBeInTheDocument();
    expect(screen.getAllByText('Search Ready').length).toBeGreaterThanOrEqual(1);
  });

  test('MarkdownRenderer renders headings, tables, and strips unsafe scripts', () => {
    render(
      <MarkdownRenderer
        content={`## Grounded Findings\n\n| Metric | Value |\n| --- | --- |\n| Recall Gain | 18.4% |\n\n<script>alert("xss")</script>`}
      />
    );

    expect(screen.getByRole('heading', { name: 'Grounded Findings' })).toBeInTheDocument();
    expect(screen.getByRole('table')).toBeInTheDocument();
    expect(screen.getByText('18.4%')).toBeInTheDocument();
    expect(document.querySelector('script')).toBeNull();
  });

  test('LoginPage submits valid credentials cleanly', async () => {
    mockLoginAccount.mockResolvedValue({ ok: true });

    render(
      <MemoryRouter>
        <LoginPage />
      </MemoryRouter>
    );

    fireEvent.change(screen.getByPlaceholderText('researcher@university.edu'), {
      target: { value: 'alice@college.edu' },
    });
    fireEvent.change(screen.getByPlaceholderText('Enter your password'), {
      target: { value: 'StrongPass123' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Sign In/i }));

    await waitFor(() => {
      expect(mockLoginAccount).toHaveBeenCalledWith({
        email: 'alice@college.edu',
        password: 'StrongPass123',
      });
    });
  });

  test('RegisterPage validates password length and mismatched confirmation', () => {
    render(
      <MemoryRouter>
        <RegisterPage />
      </MemoryRouter>
    );

    fireEvent.change(screen.getByPlaceholderText('A. Sharma'), {
      target: { value: 'A. Sharma' },
    });
    fireEvent.change(screen.getByPlaceholderText('researcher@university.edu'), {
      target: { value: 'asharma@college.edu' },
    });
    fireEvent.change(screen.getByPlaceholderText('Create a strong password'), {
      target: { value: 'Password123' },
    });
    fireEvent.change(screen.getByPlaceholderText('Re-enter password'), {
      target: { value: 'Different123' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Create Account/i }));

    expect(screen.getByText('Passwords do not match.')).toBeInTheDocument();
    expect(mockRegisterAccount).not.toHaveBeenCalled();
  });
});
