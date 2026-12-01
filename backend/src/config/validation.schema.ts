export interface EnvValidationResult {
  error?: Error;
  value: Record<string, unknown>;
}

export const envSchemaDefinition = {
  DATABASE_URL: {
    type: 'string',
    requiredInProduction: true,
  },
  JWT_SECRET: {
    type: 'string',
    requiredInProduction: true,
    defaultValue: 'dev-secret-key-change-in-production',
  },
  JWT_REFRESH_SECRET: {
    type: 'string',
    requiredInProduction: true,
    defaultValue: 'dev-refresh-secret-change-in-production',
  },
  PORT: {
    type: 'number',
    defaultValue: 3000,
  },
  NODE_ENV: {
    type: 'string',
    defaultValue: 'development',
  },
} as const;

export function validateEnvConfig(config: Record<string, unknown>): EnvValidationResult {
  const value: Record<string, unknown> = { ...config };
  const nodeEnv = typeof value.NODE_ENV === 'string' && value.NODE_ENV ? value.NODE_ENV : 'development';
  value.NODE_ENV = nodeEnv;
  const isProd = nodeEnv === 'production';

  const errors: string[] = [];

  if (value.PORT !== undefined && value.PORT !== '') {
    const port = Number(value.PORT);
    if (!Number.isInteger(port) || port < 1 || port > 65535) {
      errors.push('PORT must be an integer between 1 and 65535');
    } else {
      value.PORT = port;
    }
  } else {
    value.PORT = envSchemaDefinition.PORT.defaultValue;
  }

  for (const key of ['DATABASE_URL', 'JWT_SECRET', 'JWT_REFRESH_SECRET'] as const) {
    const raw = value[key];
    const hasVal = typeof raw === 'string' && raw.trim().length > 0;
    if (!hasVal) {
      if (isProd) {
        errors.push(`${key} is required in production`);
      } else if ('defaultValue' in envSchemaDefinition[key]) {
        value[key] = envSchemaDefinition[key].defaultValue;
      }
    }
  }

  if (isProd) {
    for (const secretKey of ['JWT_SECRET', 'JWT_REFRESH_SECRET'] as const) {
      const secret = typeof value[secretKey] === 'string' ? value[secretKey] : '';
      if (secret.length < 32) {
        errors.push(`${secretKey} must be at least 32 characters in production`);
      }
      if (secret.includes('change') || secret.includes('default')) {
        errors.push(`${secretKey} must not use a default/placeholder value in production`);
      }
    }
  }

  if (errors.length > 0) {
    return { error: new Error(`Environment validation failed: ${errors.join('; ')}`), value };
  }

  return { value };
}

/**
 * Joi-compatible validation schema object accepted by NestJS ConfigModule.forRoot({ validationSchema }).
 */
export const validationSchema = {
  validate(config: Record<string, unknown>): EnvValidationResult {
    return validateEnvConfig(config);
  },
};
