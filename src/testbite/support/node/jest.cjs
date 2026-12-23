const fs = jest.requireActual("fs"); // a test may mock it
const testFile = expect.getState().testPath;
const nameOf = () => expect.getState().currentTestName;
