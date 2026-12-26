import java.util.List;

// Common interface: Main works with any learning platform the same way.
public interface Lms {
    String getName();

    List<String> getCourses() throws LmsException;
}
