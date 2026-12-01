/**
 * User Payload Model
 *
 * Представление авторизованного пользователя из JWT токена.
 */

export interface UserPayload {
  id?: string;
  userId?: string;
  email: string;
  username: string;
}
