module.exports = {
  collectCoverage: true,
  collectCoverageFrom: ["src/**/*.{js,jsx}"],
  coverageReporters: ["text", "lcov"],
  testEnvironment: "jsdom",
};
