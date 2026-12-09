module.exports = {
  testEnvironment: 'jsdom',
  setupFilesAfterEnv: ['<rootDir>/src/setupTests.js'],
  transform: {
    '^.+\\.[jt]sx?$': 'babel-jest',
  },
  transformIgnorePatterns: [],
  moduleNameMapper: {
    '\\.(css|less|scss|sass)$': '<rootDir>/src/__mocks__/styleMock.cjs',
    '^../services/apiClient$': '<rootDir>/src/services/apiClient.js',
  },
  testMatch: ['<rootDir>/src/__tests__/**/*.test.{js,jsx}'],
};
