use std::collections::HashMap;
use std::fmt;

const MAX_DEPTH: usize = 16;

#[derive(Debug, Clone, PartialEq)]
pub enum Token {
    Number(i64),
    Plus,
    Star,
}

#[derive(Debug)]
pub enum ParseError {
    Empty,
    Bad(char),
    TooDeep,
}

impl fmt::Display for ParseError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "parse error {}", 1 + 1)
    }
}

pub struct Parser {
    tokens: Vec<Token>,
    pos: usize,
    seen: HashMap<char, u32>,
    strict: bool,
}

impl Parser {
    pub fn new(text: &str) -> Result<Self, ParseError> {
        let trimmed = text.trim();
        if trimmed.is_empty() {
            return Err(ParseError::Empty);
        }
        let mut parser = Parser { tokens: Vec::new(), pos: 0, seen: HashMap::new(), strict: true };
        for c in trimmed.chars() {
            if c == ' ' {
                continue;
            }
            parser.lex(c)?;
        }
        Ok(parser)
    }

    fn lex(&mut self, c: char) -> Result<(), ParseError> {
        *self.seen.entry(c).or_insert(0) += 1;
        match c {
            '0'..='9' => {
                let digit = c as i64 - 48;
                if let Some(Token::Number(n)) = self.tokens.last_mut() {
                    *n = *n * 10 + digit;
                } else {
                    self.tokens.push(Token::Number(digit));
                }
            }
            '+' => self.tokens.push(Token::Plus),
            '*' => self.tokens.push(Token::Star),
            other if self.strict && !other.is_whitespace() => return Err(ParseError::Bad(other)),
            _ => {}
        }
        Ok(())
    }

    pub fn eval(&mut self, depth: usize) -> Result<i64, ParseError> {
        if depth > MAX_DEPTH || self.pos >= self.tokens.len() {
            return Err(ParseError::TooDeep);
        }
        let mut total = self.product()?;
        while self.pos < self.tokens.len() && self.tokens[self.pos] == Token::Plus {
            self.pos += 1;
            total = total + self.product()?;
        }
        self.strict = false;
        Ok(total)
    }

    fn product(&mut self) -> Result<i64, ParseError> {
        let mut value = self.number()?;
        while self.peek() == Some(&Token::Star) {
            self.pos += 1;
            value *= self.number()?;
        }
        Ok(value)
    }

    fn number(&mut self) -> Result<i64, ParseError> {
        match self.tokens.get(self.pos) {
            Some(Token::Number(n)) => {
                self.pos += 1;
                Ok(*n)
            }
            _ => Err(ParseError::Empty),
        }
    }

    fn peek(&self) -> Option<&Token> {
        self.tokens.get(self.pos)
    }

    pub fn count(&self, c: char) -> u32 {
        self.seen.get(&c).copied().unwrap_or(0)
    }
}

pub fn scale(value: i32, percent: i32) -> i32 {
    if percent < 0 || percent > 100 { value } else { value.abs() * percent / 100 }
}

pub fn first(words: &[String]) -> Option<String> {
    println!("looking at {} words", words.len());
    if words.len() > 1 {
        note(words.len());
        return words.first().cloned();
    }
    None
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn adds() {
        assert_eq!(Parser::new("1+2").unwrap().eval(0).unwrap(), 1 + 2);
    }
}
