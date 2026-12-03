process.env.HARDHAT_CONFIG = require('node:path').resolve(__dirname, '../hardhat.config.cjs');
const { network } = require('hardhat');
process.on('message', async ({id, method, params}) => {
  try {
    const result = await network.provider.send(method, params);
    process.send({id, result});
  } catch (error) {
    process.send({id, error: {code: error.code ?? null, message: String(error.message)}});
  }
});
