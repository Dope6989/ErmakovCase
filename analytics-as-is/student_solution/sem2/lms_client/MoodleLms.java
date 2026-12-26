import java.io.IOException;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.List;

// Moodle platform: the web service returns JSON with course objects.
public class MoodleLms implements Lms {
    private final String url;
    private final String token;

    public MoodleLms(String url, String token) {
        this.url = stripTrailingSlash(url);
        this.token = token;
    }

    @Override
    public String getName() {
        return "Moodle";
    }

    @Override
    public List<String> getCourses() throws LmsException {
        String requestUrl = url + "/webservice/rest/server.php"
                + "?moodlewsrestformat=json"
                + "&wsfunction=core_course_get_courses"
                + "&wstoken=" + URLEncoder.encode(token, StandardCharsets.UTF_8);

        String body;
        try {
            body = Net.get(requestUrl);
        } catch (IOException e) {
            throw new LmsException(reason(e));
        } catch (IllegalArgumentException e) {
            throw new LmsException("bad URL");
        }

        // Moodle reports errors with HTTP 200, inside the JSON: {"errorcode":"..."}.
        List<String> errorCodes = Net.values(body, "errorcode");
        if (!errorCodes.isEmpty()) {
            String code = errorCodes.get(0);
            if ("invalidtoken".equals(code)) {
                throw new LmsException("invalid token");
            }
            throw new LmsException("error: " + code);
        }

        return Net.values(body, "fullname");
    }

    private static String stripTrailingSlash(String value) {
        if (value == null) {
            return "";
        }
        String result = value;
        while (result.endsWith("/")) {
            result = result.substring(0, result.length() - 1);
        }
        return result;
    }

    private static String reason(IOException e) {
        String message = e.getMessage();
        if (message != null && message.startsWith("HTTP ")) {
            return message;
        }
        if ("interrupted".equals(message)) {
            return "interrupted";
        }
        return "no connection";
    }
}
